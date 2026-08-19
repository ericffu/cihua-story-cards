#!/usr/bin/env python3
"""Focused MVP tests for parsing, quality gates, and SQLite persistence."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cihua_core import (
    CihuaError,
    REFERENCE_DIR,
    build_prompt,
    delete_card,
    generate_and_attach_image,
    generation_backend_name,
    image_generation_capability,
    load_vocabulary_bank,
    parse_words,
    random_vocabulary,
    run_agent_generation,
    save_card,
    seed_demo_cards,
    stats,
    validate_card,
    vocabulary_sources,
)


class CihuaCoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.demos = json.loads((REFERENCE_DIR / "demo-cards.json").read_text(encoding="utf-8"))

    def test_parses_english_and_spanish_unicode(self) -> None:
        self.assertEqual(parse_words("cafe, montaña; pingüino\nniño"), ["cafe", "montaña", "pingüino", "niño"])
        self.assertEqual(parse_words("harbor, Harbor, rescue"), ["harbor", "rescue"])

    def test_requires_two_to_ten_distinct_words(self) -> None:
        with self.assertRaises(CihuaError):
            parse_words("onlyone")
        with self.assertRaises(CihuaError):
            parse_words("a b c d e f g h i j k")

    def test_demo_cards_meet_story_quality_gate(self) -> None:
        for card in self.demos:
            validated = validate_card(card, [entry["input_word"] for entry in card["vocabulary"]])
            self.assertGreaterEqual(validated["quality_checks"].keys(), {"all_words_used", "meanings_accurate", "coherent_story", "complete_ending", "supporting_vocabulary_appropriate"})
            self.assertGreaterEqual(len(validated["title_zh"]), 2)
            for entry in validated["vocabulary"]:
                self.assertIn(entry["translation_phrase_zh"], validated["translation_zh"])

    def test_translation_phrase_must_exist_in_translation(self) -> None:
        card = json.loads(json.dumps(self.demos[0]))
        card["vocabulary"][0]["translation_phrase_zh"] = "译文里不存在的短语"
        with self.assertRaisesRegex(CihuaError, "没有出现在中文译文中"):
            validate_card(card)

    def test_demo_cards_persist_and_collect_stats(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "cihua.sqlite3"
            saved = seed_demo_cards(db)
            self.assertEqual(len(saved), 2)
            self.assertEqual(seed_demo_cards(db), [])
            self.assertEqual(stats(db), {"cards": 2, "vocabulary": 10, "unique_words": 10, "by_language": {"en": 1, "es": 1}})

    def test_delete_card_cascades_vocabulary(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "cihua.sqlite3"
            cards = seed_demo_cards(db)
            deleted = delete_card(cards[0]["id"], db)
            self.assertEqual(deleted, {"id": cards[0]["id"]})
            self.assertEqual(stats(db), {"cards": 1, "vocabulary": 5, "unique_words": 5, "by_language": {"es": 1}})
            with self.assertRaises(CihuaError):
                delete_card(cards[0]["id"], db)

    def test_vocabulary_sources_and_random_sampling(self) -> None:
        sources = {source["exam_code"]: source for source in vocabulary_sources()}
        self.assertGreater(sources["cet4"]["total"], 3_000)
        self.assertGreater(sources["ielts"]["total"], 4_000)
        self.assertGreaterEqual(sources["spanish-basic"]["total"], 300)
        self.assertEqual(sources["spanish-basic"]["language_code"], "es")
        for exam_code in ("cet4", "ielts", "spanish-basic"):
            sample = random_vocabulary(exam_code, 6)
            self.assertEqual(len(sample), 6)
            self.assertEqual(len({entry["word"] for entry in sample}), 6)
            self.assertTrue(all(entry["translation"] for entry in sample))

    def test_spanish_bank_preserves_diacritics_and_pos(self) -> None:
        bank = load_vocabulary_bank("spanish-basic")
        words = {entry["word"] for entry in bank["words"]}
        self.assertGreaterEqual(words, {"niño", "café", "árbol", "montaña"})
        self.assertEqual(len(words), bank["total"])
        self.assertTrue(all(entry["part_of_speech"] for entry in bank["words"]))

    def test_random_sampling_rejects_invalid_exam_or_count(self) -> None:
        with self.assertRaises(CihuaError):
            random_vocabulary("gre", 5)
        with self.assertRaises(CihuaError):
            random_vocabulary("cet4", 11)

    def test_generation_prompt_is_self_contained_for_any_agent(self) -> None:
        prompt = build_prompt(["fragile", "harbor", "rescue", "glimmer"], "en")
        self.assertIn('"quality_checks"', prompt)
        self.assertIn('"vocabulary"', prompt)
        self.assertIn("故事卡生成规范", prompt)

    def test_custom_agent_adapter_contract(self) -> None:
        card = self.demos[0]
        words = [entry["input_word"] for entry in card["vocabulary"]]

        def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            self.assertEqual(command, ["example-agent", "generate"])
            child_env = kwargs["env"]
            self.assertIsInstance(child_env, dict)
            assert isinstance(child_env, dict)
            self.assertEqual(json.loads(child_env["CIHUA_WORDS_JSON"]), words)
            self.assertEqual(child_env["CIHUA_LANGUAGE"], "en")
            self.assertIn("output-schema.json", child_env["CIHUA_OUTPUT_SCHEMA"])
            Path(child_env["CIHUA_OUTPUT_PATH"]).write_text(json.dumps(card), encoding="utf-8")
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

        configured = {
            "CIHUA_GENERATOR_COMMAND": "example-agent generate",
            "CIHUA_GENERATOR_NAME": "example-agent",
        }
        with patch.dict(os.environ, configured, clear=False), patch("cihua_core.subprocess.run", side_effect=fake_run):
            self.assertEqual(generation_backend_name(), "example-agent")
            generated = run_agent_generation(words, "en")
        self.assertEqual(generated["title"], card["title"])

    def test_generic_agent_without_image_adapter_disables_image(self) -> None:
        with patch.dict(os.environ, {"CIHUA_GENERATOR_COMMAND": "generic-agent generate"}, clear=False):
            os.environ.pop("CIHUA_IMAGE_GENERATOR_COMMAND", None)
            capability = image_generation_capability()
        self.assertFalse(capability["available"])
        self.assertEqual(capability["backend"], "generic-agent")

    def test_custom_image_adapter_generates_and_attaches_png(self) -> None:
        def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            self.assertEqual(command, ["/usr/bin/true"])
            child_env = kwargs["env"]
            self.assertIsInstance(child_env, dict)
            assert isinstance(child_env, dict)
            self.assertTrue(child_env["CIHUA_IMAGE_PROMPT"])
            Path(child_env["CIHUA_IMAGE_OUTPUT_PATH"]).write_bytes(b"\x89PNG\r\n\x1a\ncihua")
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

        with tempfile.TemporaryDirectory() as directory:
            configured = {
                "CIHUA_DATA_DIR": directory,
                "CIHUA_IMAGE_GENERATOR_COMMAND": "/usr/bin/true",
                "CIHUA_IMAGE_GENERATOR_NAME": "test-image-agent",
            }
            with patch.dict(os.environ, configured, clear=False):
                saved = save_card(self.demos[0], source="test")
                with patch("cihua_core.subprocess.run", side_effect=fake_run):
                    illustrated = generate_and_attach_image(saved)
                self.assertTrue(illustrated["image_url"].startswith("/media/"))
                self.assertTrue(Path(illustrated["image_path"]).is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
