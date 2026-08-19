#!/usr/bin/env python3
"""Command-line card management for 词话."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cihua_core import (
    CihuaError,
    attach_image,
    generation_backend_name,
    init_db,
    list_cards,
    run_agent_generation,
    save_card,
    seed_demo_cards,
    stats,
)


def emit(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="管理本地词话故事卡")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="初始化数据库")
    sub.add_parser("list", help="列出故事卡")
    sub.add_parser("stats", help="查看统计")
    sub.add_parser("seed-demo", help="写入英语和西班牙语演示卡")

    add = sub.add_parser("add", help="从 JSON 文件添加卡片")
    add.add_argument("--input", required=True, type=Path)
    add.add_argument("--source", default="agent-chat")

    generate = sub.add_parser("generate", help="调用已配置的 Agent 适配器生成并保存")
    generate.add_argument("words", nargs="+")
    generate.add_argument("--language", choices=["en", "es"], default="en")
    generate.add_argument("--source", help="写入卡片的来源标签；默认使用生成适配器名称")

    image = sub.add_parser("attach-image", help="给卡片添加本地配图")
    image.add_argument("card_id")
    image.add_argument("image", type=Path)

    args = parser.parse_args()
    try:
        if args.command == "init":
            emit({"database": str(init_db())})
        elif args.command == "list":
            emit(list_cards())
        elif args.command == "stats":
            emit(stats())
        elif args.command == "seed-demo":
            emit(seed_demo_cards())
        elif args.command == "add":
            card = json.loads(args.input.expanduser().read_text(encoding="utf-8"))
            emit(save_card(card, source=args.source))
        elif args.command == "generate":
            card = run_agent_generation(args.words, args.language)
            source = args.source or f"{generation_backend_name()}-cli"
            emit(save_card(card, source=source))
        elif args.command == "attach-image":
            emit(attach_image(args.card_id, args.image))
    except (CihuaError, OSError, json.JSONDecodeError) as exc:
        parser.exit(1, f"词话：{exc}\n")


if __name__ == "__main__":
    main()
