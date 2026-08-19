---
name: cihua-story-cards
description: Create and collect coherent English or Spanish vocabulary stories, draw random CET-4, IELTS, or basic Spanish vocabulary when the learner does not know what to study, save bilingual story cards, attach optional AI illustrations, open the local 词话 workspace, and review vocabulary as story or single-word flashcards. Use when the user asks “用这些词编故事”, “随机抽一组四级词”, “抽几个雅思词”, “随机抽几个西语词”, “做成故事词卡”, “用故事背单词”, “生成西班牙语故事卡”, “打开词话工作台”, or wants contextual vocabulary memory instead of isolated definitions.
---

# 词话

> 故事背单词 · 场景化记忆
> 来源：阿泽 / Codex 协作编辑；内容验证型 MVP；面向多 Agent 环境。

把 2–10 个目标词写进一个完整场景，生成后直接打开故事卡，再用故事卡或单词卡复习。

本 Skill 不依赖某一家 Agent 的专属能力。Codex、Claude Code、WorkBuddy、Trae 或其他 Agent，只要能读取本目录、生成结构化文本并执行本地 Python，就可以完成核心流程。

## 运行方式

- **宿主 Agent 直接生成（首选）**：当前 Agent 自己按规范生成 JSON，再调用入库脚本；不要为了生成卡片重复调用另一个大模型。
- **工作台内生成（可选）**：工作台按钮通过可配置的 Agent 命令调用模型。未配置时会兼容性尝试本机 Codex CLI，但 Codex 不是核心依赖。
- **只管理与复习**：随机抽词、导入卡片、故事库、闪卡和本地数据都不需要模型 CLI。

## 开始前

1. 读取 [references/generation-guide.md](references/generation-guide.md)。
2. 将包含本文件的目录作为 Skill 根目录；不要假定它位于 `.codex` 或任何固定产品目录。
3. 默认使用英语。只有用户明确要求西班牙语时才使用 `es`；将英语与西班牙语视作独立学习空间，不在同一组故事库或闪卡中混用。
4. 默认不生成配图。只有用户主动选择配图时才调用当前 Agent 可用的图像生成能力。
5. 只有在安装到其他 Agent、配置工作台生成按钮或排查模型调用时，才读取 [references/agent-integration.md](references/agent-integration.md)。

## 从本地词库随机抽词

用户不知道背什么时，可以从本地词库随机选择 2–10 个英语或西班牙语词：

```bash
python3 -c 'from scripts.cihua_core import random_vocabulary; print([x["word"] for x in random_vocabulary("cet4", 5)])'
python3 -c 'from scripts.cihua_core import random_vocabulary; print([x["word"] for x in random_vocabulary("ielts", 5)])'
python3 -c 'from scripts.cihua_core import random_vocabulary; print([x["word"] for x in random_vocabulary("spanish-basic", 5)])'
```

- `cet4`：大学英语四级词库。
- `ielts`：IELTS 雅思词库。
- `spanish-basic`：适合故事创作的基础西语内容词。
- 页面流程为“选择词库 → 随机抽词 → 允许删改 → 生成故事”。英语空间显示 CET-4 与 IELTS；西班牙语空间自动使用基础西语词库。
- 英语词库来自 MIT 许可的 ECDICT；西语候选词基于 CC BY-SA 3.0 的 FrequencyWords 数据并由词话筛选、补充中文释义。具体版本与过滤方式见 [references/vocabulary-sources.md](references/vocabulary-sources.md)。

## 生成并保存故事卡

1. 接收 2–10 个目标词，去重但保留用户原始拼写。西班牙语必须保留重音符号、`ü` 和 `ñ`。
2. 按 [references/output-schema.json](references/output-schema.json) 生成结构化卡片。
3. 先在内部检查目标词覆盖、词义准确、叙事连贯和结尾完整；任何一项不通过都先重写。
4. 允许目标词以自然变形进入故事，并记录 `input_word`、`lemma` 和 `used_form`。
5. 将 JSON 保存为临时文件，然后从 Skill 根目录运行：

   ```bash
   python3 scripts/manage_cards.py add --input /absolute/path/to/card.json --source agent-chat
   ```

   将 `agent-chat` 换成有辨识度的来源标签，例如 `claude-code-chat`、`workbuddy-chat` 或 `codex-chat`。

6. 告知用户卡片标题、语言、收录词数和工作台位置，不要把完整 JSON 贴进对话。

如果已经配置工作台生成适配器，也可通过统一入口生成并保存：

```bash
python3 scripts/manage_cards.py generate --language en fragile harbor rescue glimmer
python3 scripts/manage_cards.py generate --language es brisa sendero valiente recuerdo
```

`generate` 使用 `CIHUA_GENERATOR_COMMAND` 指向的 Agent 适配器；未配置时仅作为兼容路径尝试本机 Codex。普通对话内优先使用“当前 Agent 直接生成 → add”，无需配置该入口。

## 可选配图

用户选择配图时：

1. 使用卡片的 `image_prompt`，生成无文字、无水印、适合 4:3 卡片裁切的叙事插图。
2. 生成完成后运行：

   ```bash
   python3 scripts/manage_cards.py attach-image CARD_ID /absolute/path/to/image.png
   ```

3. 当前环境没有图像生成工具时，仍保存文本卡，并把 `image_prompt` 留给用户后续补图。

## 打开工作台

运行：

```bash
python3 scripts/server.py --open
```

工作台提供干净的创作输入页、按当前学习空间分开的故事库，以及带翻页动效的故事卡和单词卡。语言入口默认英语；西班牙语只放在“更多语言”中。故事库与闪卡不依赖模型；只有页面里的“生成故事”按钮需要可用的 Agent 适配器。

## 安装与接入

分发时保留整个目录。Agent 支持 Skill 目录时，将它复制或链接到该产品约定的用户级或项目级 Skill 位置；不支持 Skill 发现时，直接把本目录作为项目上下文，并让 Agent 读取 `SKILL.md`。不要在本 Skill 内写死某个产品的安装路径、账号或 API Key。简要安装说明见 [README.md](README.md)，适配器契约见 [references/agent-integration.md](references/agent-integration.md)。

## 约束

- 故事保持 80–250 词；优先讲圆故事，不为压字数硬塞词。
- 不做间隔复习计划、打卡或学习进度算法。
- 不修改同目录外的 `word-scene-memory` Skill。
- 不把用户学习记录上传到云端；数据只保存在本地 SQLite。
- 模型凭据和权限由宿主 Agent 或用户配置的适配器管理；本 Skill 不读取、复制或保存 API Key。
