# 词话 · 故事背单词

词话（`cihua-story-cards`）是一个本地优先的词汇故事 Skill：把 2–10 个英语或西班牙语目标词写进完整场景，保存成双语故事卡，并在可翻面的网页工作台中复习故事和单词。

## 能做什么

- 使用指定词汇生成英语或西班牙语故事卡，并检查词义、叙事与结尾完整性。
- 从 CET-4、IELTS 或基础西语词库随机抽取 2–10 个词。
- 保存中文译文、译文词汇高亮、发音、词性、释义与故事原句。
- 在本地工作台中浏览故事库、管理卡片，并在故事卡与单词卡之间复习。
- 在宿主支持时生成故事配图；不支持时自动禁用，不影响文本故事卡。
- 通过适配器接入 Codex、Claude Code、WorkBuddy、Trae 或其他能生成结构化文本并执行 Python 的 Agent。

## 安装到 Codex

把下面整段发给 Codex：

```text
请安装或更新名为 cihua-story-cards 的 Codex Skill。

仓库地址：https://github.com/ericffu/cihua-story-cards.git

请将仓库克隆到临时目录，然后把仓库根目录完整安装或更新到 `${CODEX_HOME:-$HOME/.codex}/skills/cihua-story-cards`。不要只复制 SKILL.md；必须保留 agents、assets、references 和 scripts。安装后请确认 `${CODEX_HOME:-$HOME/.codex}/skills/cihua-story-cards/SKILL.md` 位于安装目录根部，运行 Skill 校验，并向我说明以后如何调用 `$cihua-story-cards`。
```

## 最小调用示例

```text
$cihua-story-cards 用 fragile、harbor、rescue 和 glimmer 编一个英语故事并保存成词卡。
```

## 本地工作台

核心脚本只使用 Python 标准库。初始化并启动：

```bash
python3 scripts/manage_cards.py init
python3 scripts/server.py --open
```

页面中的故事库和闪卡不依赖模型。工作台内的“生成故事”按钮会优先使用配置好的 `CIHUA_GENERATOR_COMMAND`；未配置时仅兼容性尝试本机 Codex CLI。完整适配器契约见 [`references/agent-integration.md`](references/agent-integration.md)。

## 本地数据与打包

学习记录默认保存在 `data/cihua.sqlite3`，配图保存在 `data/images/`；两者都不会进入发布包。创建安全发布包：

```bash
python3 scripts/package_skill.py
```

压缩包会写入被 Git 忽略的 `artifacts/`，并自动排除本地数据、生成图片、缓存与系统文件。

## 来源与许可

词库来源与第三方许可见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) 和 [`references/vocabulary-sources.md`](references/vocabulary-sources.md)。正式公开发布前，还需要为词话自身代码与品牌素材选择项目级许可证。

详细行为、触发方式和约束见 [`SKILL.md`](SKILL.md)。
