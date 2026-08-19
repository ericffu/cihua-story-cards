#!/usr/bin/env python3
"""Build a privacy-safe, installable zip of the 词话 skill."""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = SKILL_ROOT / "artifacts" / "cihua-story-cards.zip"
EXCLUDED_PARTS = {".git", ".DS_Store", ".venv", "__pycache__", "artifacts", "data"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}


def publishable_files() -> list[Path]:
    files: list[Path] = []
    for path in SKILL_ROOT.rglob("*"):
        relative = path.relative_to(SKILL_ROOT)
        if path.is_symlink() or not path.is_file():
            continue
        if any(part in EXCLUDED_PARTS for part in relative.parts):
            continue
        if path.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.as_posix())


def build_package(output: Path) -> tuple[Path, int]:
    if not (SKILL_ROOT / "SKILL.md").is_file():
        raise SystemExit("SKILL.md 必须位于项目根目录。")
    destination = output.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    files = publishable_files()
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            archive.write(path, Path(SKILL_ROOT.name) / path.relative_to(SKILL_ROOT))
    return destination, len(files)


def main() -> None:
    parser = argparse.ArgumentParser(description="打包可发布的词话 Skill")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    destination, count = build_package(args.output)
    print(f"已打包 {count} 个文件：{destination}")


if __name__ == "__main__":
    main()
