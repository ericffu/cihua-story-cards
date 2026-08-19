#!/usr/bin/env python3
"""Build compact CET-4 and IELTS word banks from the MIT-licensed ECDICT CSV."""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path


SOURCE_URL = "https://github.com/skywind3000/ECDICT"
SOURCE_REVISION = "bc015ed2e24a7abef49fc6dbbb7fe32c1dadaf8b"
EXAMS = {
    "cet4": {"label": "大学英语四级", "tag": "cet4"},
    "ielts": {"label": "IELTS 雅思", "tag": "ielts"},
}
WORD_PATTERN = re.compile(r"^[a-z][a-z'-]{1,29}$")


def rank(value: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def compact_translation(value: str) -> str:
    lines = (value or "").replace("\\n", "\n").splitlines()
    first = lines[0].strip() if lines else ""
    return first[:160]


def build(csv_path: Path, output_dir: Path) -> None:
    banks: dict[str, dict[str, dict[str, object]]] = {code: {} for code in EXAMS}
    with csv_path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            word = (row.get("word") or "").strip().lower()
            tags = set((row.get("tag") or "").split())
            translation = compact_translation(row.get("translation") or "")
            if not WORD_PATTERN.fullmatch(word) or not translation:
                continue
            for code, meta in EXAMS.items():
                if meta["tag"] not in tags or word in banks[code]:
                    continue
                bnc = rank(row.get("bnc") or "")
                frq = rank(row.get("frq") or "")
                banks[code][word] = {
                    "word": word,
                    "phonetic": (row.get("phonetic") or "").strip(),
                    "translation": translation,
                    "frequency_rank": frq or bnc,
                }

    output_dir.mkdir(parents=True, exist_ok=True)
    for code, meta in EXAMS.items():
        words = sorted(
            banks[code].values(),
            key=lambda item: (int(item["frequency_rank"]) <= 0, int(item["frequency_rank"]) or 999999, str(item["word"])),
        )
        payload = {
            "exam_code": code,
            "label": meta["label"],
            "source": "ECDICT",
            "source_url": SOURCE_URL,
            "source_revision": SOURCE_REVISION,
            "license": "MIT",
            "total": len(words),
            "words": words,
        }
        (output_dir / f"{code}.json").write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="从 ECDICT 构建词话考试词库")
    parser.add_argument("--source", type=Path, required=True, help="ECDICT ecdict.csv 路径")
    parser.add_argument("--output", type=Path, required=True, help="输出目录")
    args = parser.parse_args()
    build(args.source, args.output)


if __name__ == "__main__":
    main()
