#!/usr/bin/env python3
"""Persistence, validation, and agent-agnostic generation for 词话."""

from __future__ import annotations

import json
import os
import re
import secrets
import shlex
import shutil
import sqlite3
import subprocess
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator


SKILL_ROOT = Path(__file__).resolve().parents[1]
REFERENCE_DIR = SKILL_ROOT / "references"
ASSET_DIR = SKILL_ROOT / "assets"
VOCABULARY_DIR = ASSET_DIR / "vocabulary"
DEFAULT_DATA_DIR = SKILL_ROOT / "data"
VOCABULARY_EXAMS = {
    "cet4": {"label": "大学英语四级", "short_label": "CET-4", "language_code": "en", "min_length": 4},
    "ielts": {"label": "IELTS 雅思", "short_label": "IELTS", "language_code": "en", "min_length": 4},
    "spanish-basic": {"label": "西语基础词汇", "short_label": "ES BASIC", "language_code": "es", "min_length": 2},
}
RANDOM_EXCLUSIONS = {
    "about", "after", "again", "against", "among", "because", "before", "being", "between",
    "could", "during", "every", "first", "from", "have", "into", "other", "over", "should",
    "some", "such", "than", "that", "their", "there", "these", "they", "this", "those", "through",
    "under", "very", "were", "what", "when", "where", "which", "while", "with", "would", "your",
}
LEGACY_TITLE_ZH = {
    "The Lighthouse Ledger": "灯塔账簿",
    "El recuerdo del sendero azul": "蓝色小径的回忆",
    "The Fossil That Glowed": "发光的化石",
}


class CihuaError(ValueError):
    """Raised for user-correctable 词话 errors."""


def data_dir() -> Path:
    path = Path(os.environ.get("CIHUA_DATA_DIR", DEFAULT_DATA_DIR)).expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    (path / "images").mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return data_dir() / "cihua.sqlite3"


SCHEMA = """
CREATE TABLE IF NOT EXISTS story_cards (
    id TEXT PRIMARY KEY,
    language_code TEXT NOT NULL CHECK (language_code IN ('en', 'es')),
    title TEXT NOT NULL,
    title_zh TEXT NOT NULL DEFAULT '',
    story_text TEXT NOT NULL,
    translation_zh TEXT NOT NULL,
    image_path TEXT,
    image_prompt TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS vocabulary_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id TEXT NOT NULL REFERENCES story_cards(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    input_word TEXT NOT NULL,
    lemma TEXT NOT NULL,
    used_form TEXT NOT NULL,
    pronunciation TEXT NOT NULL DEFAULT '',
    part_of_speech TEXT NOT NULL,
    grammar_note TEXT NOT NULL DEFAULT '',
    meaning_zh TEXT NOT NULL,
    translation_phrase_zh TEXT NOT NULL DEFAULT '',
    story_sentence TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_story_cards_language_created
ON story_cards(language_code, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_vocabulary_entries_card
ON vocabulary_entries(card_id, position);
"""


@contextmanager
def connect(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(path or db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(path: Path | None = None) -> Path:
    target = path or db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with connect(target) as conn:
        conn.executescript(SCHEMA)
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(story_cards)").fetchall()}
        if "title_zh" not in columns:
            conn.execute("ALTER TABLE story_cards ADD COLUMN title_zh TEXT NOT NULL DEFAULT ''")
        vocabulary_columns = {row["name"] for row in conn.execute("PRAGMA table_info(vocabulary_entries)").fetchall()}
        if "translation_phrase_zh" not in vocabulary_columns:
            conn.execute("ALTER TABLE vocabulary_entries ADD COLUMN translation_phrase_zh TEXT NOT NULL DEFAULT ''")
        conn.executemany(
            "UPDATE story_cards SET title_zh = ? WHERE title = ? AND title_zh = ''",
            [(title_zh, title) for title, title_zh in LEGACY_TITLE_ZH.items()],
        )
        conn.execute("PRAGMA optimize")
    return target


def parse_words(raw: str | Iterable[str]) -> list[str]:
    if isinstance(raw, str):
        candidates = re.split(r"[,，、;；\s]+", raw)
    else:
        candidates = list(raw)

    words: list[str] = []
    seen: set[str] = set()
    for item in candidates:
        word = str(item).strip()
        if not word:
            continue
        if len(word) > 60:
            raise CihuaError(f"单词过长：{word[:20]}…")
        if not any(char.isalpha() for char in word):
            raise CihuaError(f"请输入英文或西班牙语单词：{word}")
        if any(not (char.isalpha() or char in "-'’") for char in word):
            raise CihuaError(f"暂不支持包含数字或符号的词：{word}")
        key = word.casefold()
        if key not in seen:
            words.append(word)
            seen.add(key)

    if not 2 <= len(words) <= 10:
        raise CihuaError("每张故事卡需要 2–10 个不重复的单词。")
    return words


def language_name(language_code: str) -> str:
    if language_code == "en":
        return "English"
    if language_code == "es":
        return "Español"
    raise CihuaError("仅支持英语 en 和西班牙语 es。")


def load_vocabulary_bank(exam_code: str) -> dict[str, Any]:
    if exam_code not in VOCABULARY_EXAMS:
        raise CihuaError("请选择可用的英语或西语词库。")
    path = VOCABULARY_DIR / f"{exam_code}.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CihuaError(f"{VOCABULARY_EXAMS[exam_code]['short_label']} 词库暂时不可用。") from exc
    if not isinstance(payload.get("words"), list):
        raise CihuaError("考试词库格式无效。")
    return payload


def vocabulary_sources() -> list[dict[str, Any]]:
    sources = []
    for code, meta in VOCABULARY_EXAMS.items():
        bank = load_vocabulary_bank(code)
        sources.append({
            "exam_code": code,
            "language_code": meta["language_code"],
            "label": meta["label"],
            "short_label": meta["short_label"],
            "total": int(bank.get("total", len(bank["words"]))),
            "source": bank.get("source", "ECDICT"),
            "license": bank.get("license", "MIT"),
        })
    return sources


def random_vocabulary(exam_code: str, count: int = 5) -> list[dict[str, Any]]:
    if not 2 <= count <= 10:
        raise CihuaError("每次请随机选择 2–10 个单词。")
    bank = load_vocabulary_bank(exam_code)
    min_length = int(VOCABULARY_EXAMS[exam_code]["min_length"])
    eligible = [
        entry for entry in bank["words"]
        if isinstance(entry, dict)
        and min_length <= len(str(entry.get("word", ""))) <= 16
        and str(entry.get("word", "")) not in RANDOM_EXCLUSIONS
        and (not int(entry.get("frequency_rank") or 0) or int(entry.get("frequency_rank") or 0) <= 50000)
    ]
    if len(eligible) < count:
        raise CihuaError("这个词库暂时没有足够的可用词汇。")
    return secrets.SystemRandom().sample(eligible, count)


def recommended_length(word_count: int) -> tuple[int, int]:
    if word_count <= 4:
        return 80, 140
    if word_count <= 7:
        return 120, 190
    return 170, 250


def count_story_words(text: str) -> int:
    return len(re.findall(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", text, flags=re.UNICODE))


def _contains_form(story: str, form: str) -> bool:
    if not form:
        return False
    return re.search(rf"(?<!\w){re.escape(form)}(?!\w)", story, flags=re.IGNORECASE | re.UNICODE) is not None


def validate_card(card: dict[str, Any], expected_words: Iterable[str] | None = None) -> dict[str, Any]:
    required = {
        "language_code",
        "title",
        "title_zh",
        "story_text",
        "translation_zh",
        "image_prompt",
        "quality_checks",
        "vocabulary",
    }
    missing = sorted(required - set(card))
    if missing:
        raise CihuaError("卡片缺少字段：" + ", ".join(missing))

    language_name(str(card["language_code"]))
    story = str(card["story_text"]).strip()
    story_count = count_story_words(story)
    if not 80 <= story_count <= 250:
        raise CihuaError(f"故事长度为 {story_count} 词，应在 80–250 词之间。")
    if len(str(card["translation_zh"]).strip()) < 20:
        raise CihuaError("中文译文不完整。")

    checks = card.get("quality_checks") or {}
    check_names = ("all_words_used", "meanings_accurate", "coherent_story", "complete_ending", "supporting_vocabulary_appropriate")
    if not all(checks.get(name) is True for name in check_names):
        raise CihuaError("故事未通过完整性与连贯性检查。")

    vocabulary = card.get("vocabulary")
    if not isinstance(vocabulary, list) or not 2 <= len(vocabulary) <= 10:
        raise CihuaError("词汇条目必须包含 2–10 项。")

    expected = parse_words(expected_words) if expected_words is not None else None
    actual_inputs: list[str] = []
    for index, entry in enumerate(vocabulary, start=1):
        for key in ("input_word", "lemma", "used_form", "part_of_speech", "meaning_zh", "translation_phrase_zh", "story_sentence"):
            if not str(entry.get(key, "")).strip():
                raise CihuaError(f"第 {index} 个词汇条目缺少 {key}。")
        translation_phrase = str(entry["translation_phrase_zh"]).strip()
        if translation_phrase not in str(card["translation_zh"]):
            raise CihuaError(
                f"第 {index} 个词汇 {entry['input_word']} 的译文对应短语“{translation_phrase}”没有出现在中文译文中。"
            )
        actual_inputs.append(str(entry["input_word"]).strip())
        forms = (str(entry.get("used_form", "")), str(entry.get("lemma", "")), str(entry.get("input_word", "")))
        if not any(_contains_form(story, form) for form in forms):
            raise CihuaError(f"故事中没有找到词汇 {entry['input_word']} 的原形或自然变形。")

    if expected is not None and {word.casefold() for word in expected} != {word.casefold() for word in actual_inputs}:
        raise CihuaError("返回词汇与输入词汇不一致。")

    normalized = dict(card)
    normalized["story_text"] = story
    normalized["title"] = str(card["title"]).strip()
    normalized["title_zh"] = str(card["title_zh"]).strip()
    if len(normalized["title_zh"]) < 2:
        raise CihuaError("中文故事标题不完整。")
    normalized["translation_zh"] = str(card["translation_zh"]).strip()
    normalized["image_prompt"] = str(card.get("image_prompt", "")).strip()
    normalized["vocabulary"] = vocabulary
    return normalized


def build_prompt(words: Iterable[str], language_code: str) -> str:
    clean_words = parse_words(words)
    label = language_name(language_code)
    low, high = recommended_length(len(clean_words))
    guide = (REFERENCE_DIR / "generation-guide.md").read_text(encoding="utf-8")
    schema = (REFERENCE_DIR / "output-schema.json").read_text(encoding="utf-8")
    return f"""Create one 词话 vocabulary story card.

Target language: {label} ({language_code})
Target words: {json.dumps(clean_words, ensure_ascii=False)}
Recommended story length: {low}–{high} words; hard limit 80–250 words.

Follow this generation guide exactly:

{guide}

Return only the JSON object required by this output schema:

{schema}

Before returning, silently rewrite the story if any quality check would be false. The vocabulary input_word values must match the supplied target words exactly, while used_form may record a natural inflection that appears in the story.
"""


def generation_backend_name() -> str:
    configured = os.environ.get("CIHUA_GENERATOR_COMMAND", "").strip()
    if configured:
        return os.environ.get("CIHUA_GENERATOR_NAME", "custom-agent").strip() or "custom-agent"
    if shutil.which("codex"):
        return "codex"
    return "unconfigured"


def _configured_command(variable: str) -> list[str] | None:
    configured = os.environ.get(variable, "").strip()
    if not configured:
        return None
    try:
        command = shlex.split(configured)
    except ValueError as exc:
        raise CihuaError(f"{variable} 格式无效。") from exc
    if not command:
        raise CihuaError(f"{variable} 不能为空。")
    return command


def _custom_generator_command() -> list[str] | None:
    return _configured_command("CIHUA_GENERATOR_COMMAND")


def _custom_image_generator_command() -> list[str] | None:
    return _configured_command("CIHUA_IMAGE_GENERATOR_COMMAND")


def image_generation_capability() -> dict[str, Any]:
    """Report whether this host can turn an image prompt into a local PNG.

    Custom story adapters are treated as generic Agents and must opt in with a
    separate image adapter. The Codex compatibility path is enabled only when
    the local CLI explicitly reports its built-in image generation feature.
    """
    if os.environ.get("CIHUA_DISABLE_IMAGE_GENERATION", "").strip().lower() in {"1", "true", "yes"}:
        return {
            "available": False,
            "backend": "disabled",
            "reason": "当前宿主已关闭生图能力。",
        }

    try:
        custom_command = _custom_image_generator_command()
    except CihuaError as exc:
        return {"available": False, "backend": "custom-agent", "reason": str(exc)}
    if custom_command:
        executable = custom_command[0]
        resolved = Path(executable).expanduser().is_file() if "/" in executable else bool(shutil.which(executable))
        if not resolved:
            return {
                "available": False,
                "backend": os.environ.get("CIHUA_IMAGE_GENERATOR_NAME", "custom-agent"),
                "reason": f"未找到生图适配器命令：{executable}",
            }
        return {
            "available": True,
            "backend": os.environ.get("CIHUA_IMAGE_GENERATOR_NAME", "custom-agent").strip() or "custom-agent",
            "reason": "",
        }

    if os.environ.get("CIHUA_GENERATOR_COMMAND", "").strip():
        return {
            "available": False,
            "backend": "generic-agent",
            "reason": "当前 Agent 没有配置生图适配器，已自动关闭。",
        }

    codex = shutil.which("codex")
    if not codex:
        return {
            "available": False,
            "backend": "unconfigured",
            "reason": "当前 Agent 不提供生图能力，已自动关闭。",
        }
    try:
        result = subprocess.run(
            [codex, "features", "list"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        result = None
    supported = bool(
        result
        and result.returncode == 0
        and re.search(r"^image_generation\s+\S+\s+true\s*$", result.stdout, re.MULTILINE)
    )
    return {
        "available": supported,
        "backend": "codex" if supported else "codex-unavailable",
        "reason": "" if supported else "此 Codex 环境未启用内置生图，已自动关闭。",
    }


def generate_and_attach_image(card: dict[str, Any], timeout: int = 210) -> dict[str, Any]:
    """Generate one story illustration and attach it without risking the text card."""
    card_id = str(card.get("id", "")).strip()
    image_prompt = str(card.get("image_prompt", "")).strip()
    if not card_id or not image_prompt:
        raise CihuaError("故事卡缺少可用的配图提示词。")

    capability = image_generation_capability()
    if not capability["available"]:
        raise CihuaError(str(capability["reason"]))

    with tempfile.TemporaryDirectory(prefix="cihua-image-") as temp_dir:
        output_path = Path(temp_dir) / "illustration.png"
        custom_command = _custom_image_generator_command()
        if custom_command:
            command = custom_command
            prompt = image_prompt
        else:
            command = [
                "codex",
                "exec",
                "--ephemeral",
                "--config",
                'model_reasoning_effort="low"',
                "--config",
                'model_provider="cihua_http"',
                "--config",
                'model_providers.cihua_http.name="Cihua HTTPS"',
                "--config",
                'model_providers.cihua_http.base_url="https://chatgpt.com/backend-api/codex"',
                "--config",
                'model_providers.cihua_http.wire_api="responses"',
                "--config",
                "model_providers.cihua_http.requires_openai_auth=true",
                "--config",
                "model_providers.cihua_http.supports_websockets=false",
                "--sandbox",
                "workspace-write",
                "--skip-git-repo-check",
                "-C",
                str(SKILL_ROOT),
                "-",
            ]
            prompt = f"""$imagegen Generate one image using the built-in image generation tool.

Use case: illustration-story
Asset type: 词话 vocabulary story card illustration
Primary request: {image_prompt}
Composition: 4:3 landscape editorial illustration, one clear narrative moment.
Constraints: no text, no letters, no logo, no watermark.

After generation, copy the selected generated PNG to this exact path:
{output_path}

Do not finish until that file exists and is non-empty. Return only a brief completion message.
"""

        child_env = os.environ.copy()
        child_env.update({
            "CIHUA_IMAGE_OUTPUT_PATH": str(output_path),
            "CIHUA_IMAGE_PROMPT": image_prompt,
            "CIHUA_CARD_ID": card_id,
            "CIHUA_SKILL_ROOT": str(SKILL_ROOT),
        })
        try:
            process = subprocess.run(
                command,
                input=prompt,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
                cwd=SKILL_ROOT,
                env=child_env,
                check=False,
            )
        except FileNotFoundError as exc:
            raise CihuaError(f"未找到生图适配器命令：{command[0]}") from exc
        except subprocess.TimeoutExpired as exc:
            raise CihuaError(f"{capability['backend']} 生图超过 {timeout} 秒仍未完成。") from exc

        if process.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
            detail = (process.stderr or process.stdout or "没有生成图片文件").strip().splitlines()
            tail = detail[-1] if detail else "没有生成图片文件"
            raise CihuaError(f"{capability['backend']} 生图失败：{tail[:300]}")
        if output_path.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            raise CihuaError(f"{capability['backend']} 没有返回有效的 PNG 图片。")
        return attach_image(card_id, output_path)


def run_agent_generation(words: Iterable[str], language_code: str, timeout: int = 90) -> dict[str, Any]:
    """Generate through a configured agent adapter, with Codex as a compatibility fallback.

    A custom adapter receives the prompt on stdin plus paths and request metadata in
    CIHUA_* environment variables. It may write JSON to CIHUA_OUTPUT_PATH or print
    the JSON object to stdout. Commands are parsed without a shell.
    """
    clean_words = parse_words(words)
    language_name(language_code)
    prompt = build_prompt(clean_words, language_code)
    schema_path = REFERENCE_DIR / "output-schema.json"

    with tempfile.TemporaryDirectory(prefix="cihua-") as temp_dir:
        output_path = Path(temp_dir) / "card.json"
        command = _custom_generator_command()
        backend = generation_backend_name()
        if command is None:
            if backend != "codex":
                raise CihuaError(
                    "没有可用的工作台生成适配器。当前 Agent 可以直接生成卡片 JSON 后运行 "
                    "manage_cards.py add，或配置 CIHUA_GENERATOR_COMMAND；详见 "
                    "references/agent-integration.md。"
                )
            command = [
                "codex",
                "exec",
                "--ephemeral",
                "--config",
                'model_reasoning_effort="low"',
                "--config",
                'model_provider="cihua_http"',
                "--config",
                'model_providers.cihua_http.name="Cihua HTTPS"',
                "--config",
                'model_providers.cihua_http.base_url="https://chatgpt.com/backend-api/codex"',
                "--config",
                'model_providers.cihua_http.wire_api="responses"',
                "--config",
                "model_providers.cihua_http.requires_openai_auth=true",
                "--config",
                "model_providers.cihua_http.supports_websockets=false",
                "--sandbox",
                "read-only",
                "--skip-git-repo-check",
                "--output-schema",
                str(schema_path),
                "--output-last-message",
                str(output_path),
                "-C",
                str(SKILL_ROOT),
                "-",
            ]

        child_env = os.environ.copy()
        child_env.update({
            "CIHUA_OUTPUT_PATH": str(output_path),
            "CIHUA_OUTPUT_SCHEMA": str(schema_path),
            "CIHUA_SKILL_ROOT": str(SKILL_ROOT),
            "CIHUA_LANGUAGE": language_code,
            "CIHUA_WORDS_JSON": json.dumps(clean_words, ensure_ascii=False),
        })
        try:
            process = subprocess.run(
                command,
                input=prompt,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout,
                cwd=SKILL_ROOT,
                env=child_env,
                check=False,
            )
        except FileNotFoundError as exc:
            raise CihuaError(f"未找到生成适配器命令：{command[0]}") from exc
        except subprocess.TimeoutExpired as exc:
            raise CihuaError(f"{backend} 生成超过 {timeout} 秒仍未完成，已自动停止。") from exc

        if process.returncode != 0 or not output_path.exists():
            if process.returncode != 0:
                detail = (process.stderr or process.stdout or "未知错误").strip().splitlines()
                tail = detail[-1] if detail else "未知错误"
                raise CihuaError(f"{backend} 生成失败：{tail[:300]}")
            output_text = process.stdout.strip()
            if not output_text:
                raise CihuaError(
                    f"{backend} 没有返回卡片 JSON；请写入 CIHUA_OUTPUT_PATH 或只在 stdout 输出 JSON。"
                )
            output_path.write_text(output_text, encoding="utf-8")

        try:
            card = json.loads(output_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise CihuaError(f"{backend} 返回的卡片格式无效。") from exc
    return validate_card(card, clean_words)


def run_codex_generation(words: Iterable[str], language_code: str, timeout: int = 90) -> dict[str, Any]:
    """Backward-compatible alias for older callers."""
    return run_agent_generation(words, language_code, timeout)


def save_card(card: dict[str, Any], source: str = "agent", path: Path | None = None) -> dict[str, Any]:
    validated = validate_card(card)
    init_db(path)
    card_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    with connect(path) as conn:
        conn.execute(
            """INSERT INTO story_cards
               (id, language_code, title, title_zh, story_text, translation_zh, image_path, image_prompt, source, created_at)
               VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?)""",
            (
                card_id,
                validated["language_code"],
                validated["title"],
                validated["title_zh"],
                validated["story_text"],
                validated["translation_zh"],
                validated["image_prompt"],
                source,
                created_at,
            ),
        )
        conn.executemany(
            """INSERT INTO vocabulary_entries
               (card_id, position, input_word, lemma, used_form, pronunciation, part_of_speech, grammar_note, meaning_zh, translation_phrase_zh, story_sentence)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (
                    card_id,
                    position,
                    entry["input_word"],
                    entry["lemma"],
                    entry["used_form"],
                    entry.get("pronunciation", ""),
                    entry["part_of_speech"],
                    entry.get("grammar_note", ""),
                    entry["meaning_zh"],
                    entry["translation_phrase_zh"],
                    entry["story_sentence"],
                )
                for position, entry in enumerate(validated["vocabulary"])
            ],
        )
    return get_card(card_id, path)


def _row_to_card(row: sqlite3.Row, entries: list[sqlite3.Row]) -> dict[str, Any]:
    image_path = row["image_path"]
    return {
        "id": row["id"],
        "language_code": row["language_code"],
        "title": row["title"],
        "title_zh": row["title_zh"],
        "story_text": row["story_text"],
        "translation_zh": row["translation_zh"],
        "image_path": image_path,
        "image_url": f"/media/{Path(image_path).name}" if image_path else None,
        "image_prompt": row["image_prompt"],
        "source": row["source"],
        "created_at": row["created_at"],
        "word_count": count_story_words(row["story_text"]),
        "vocabulary": [dict(entry) for entry in entries],
    }


def get_card(card_id: str, path: Path | None = None) -> dict[str, Any]:
    init_db(path)
    with connect(path) as conn:
        row = conn.execute("SELECT * FROM story_cards WHERE id = ?", (card_id,)).fetchone()
        if row is None:
            raise CihuaError("没有找到这张故事卡。")
        entries = conn.execute(
            """SELECT input_word, lemma, used_form, pronunciation, part_of_speech,
                      grammar_note, meaning_zh, translation_phrase_zh, story_sentence
               FROM vocabulary_entries WHERE card_id = ? ORDER BY position""",
            (card_id,),
        ).fetchall()
    return _row_to_card(row, entries)


def list_cards(language_code: str | None = None, path: Path | None = None) -> list[dict[str, Any]]:
    init_db(path)
    if language_code:
        language_name(language_code)
    with connect(path) as conn:
        if language_code:
            rows = conn.execute(
                "SELECT * FROM story_cards WHERE language_code = ? ORDER BY created_at DESC",
                (language_code,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM story_cards ORDER BY created_at DESC").fetchall()
        cards = []
        for row in rows:
            entries = conn.execute(
                """SELECT input_word, lemma, used_form, pronunciation, part_of_speech,
                          grammar_note, meaning_zh, translation_phrase_zh, story_sentence
                   FROM vocabulary_entries WHERE card_id = ? ORDER BY position""",
                (row["id"],),
            ).fetchall()
            cards.append(_row_to_card(row, entries))
    return cards


def delete_card(card_id: str, path: Path | None = None) -> dict[str, str]:
    init_db(path)
    with connect(path) as conn:
        row = conn.execute("SELECT image_path FROM story_cards WHERE id = ?", (card_id,)).fetchone()
        if row is None:
            raise CihuaError("没有找到要删除的故事卡。")
        conn.execute("DELETE FROM story_cards WHERE id = ?", (card_id,))

    image_path = str(row["image_path"] or "").strip()
    if image_path:
        image = Path(image_path).expanduser().resolve()
        image_root = (data_dir() / "images").resolve()
        if image.parent == image_root:
            image.unlink(missing_ok=True)
    return {"id": card_id}


def stats(path: Path | None = None) -> dict[str, Any]:
    init_db(path)
    with connect(path) as conn:
        totals = conn.execute(
            """SELECT COUNT(DISTINCT c.id) AS cards,
                      COUNT(v.id) AS vocabulary,
                      COUNT(DISTINCT lower(v.lemma)) AS unique_words
               FROM story_cards c LEFT JOIN vocabulary_entries v ON v.card_id = c.id"""
        ).fetchone()
        by_language = conn.execute(
            "SELECT language_code, COUNT(*) AS cards FROM story_cards GROUP BY language_code"
        ).fetchall()
    return {
        "cards": totals["cards"],
        "vocabulary": totals["vocabulary"],
        "unique_words": totals["unique_words"],
        "by_language": {row["language_code"]: row["cards"] for row in by_language},
    }


def attach_image(card_id: str, image: Path, path: Path | None = None) -> dict[str, Any]:
    source = image.expanduser().resolve()
    if not source.is_file():
        raise CihuaError(f"图片不存在：{source}")
    suffix = source.suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise CihuaError("配图仅支持 PNG、JPG 或 WebP。")
    destination = data_dir() / "images" / f"{card_id}{suffix}"
    shutil.copy2(source, destination)
    init_db(path)
    with connect(path) as conn:
        result = conn.execute(
            "UPDATE story_cards SET image_path = ? WHERE id = ?", (str(destination), card_id)
        )
        if result.rowcount == 0:
            destination.unlink(missing_ok=True)
            raise CihuaError("没有找到要添加配图的故事卡。")
    return get_card(card_id, path)


def seed_demo_cards(path: Path | None = None) -> list[dict[str, Any]]:
    demo_cards = json.loads((REFERENCE_DIR / "demo-cards.json").read_text(encoding="utf-8"))
    existing = {(card["language_code"], card["title"]) for card in list_cards(path=path)}
    saved = []
    for card in demo_cards:
        key = (card["language_code"], card["title"])
        if key not in existing:
            saved.append(save_card(card, source="demo", path=path))
    return saved
