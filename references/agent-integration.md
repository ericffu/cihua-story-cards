# Agent 接入约定

仅在安装到其他 Agent、配置工作台生成按钮或排查模型调用时读取本文件。

## 最小能力

词话的核心协议只有三步：

1. Agent 读取 `generation-guide.md` 与 `output-schema.json`。
2. Agent 生成一份符合 schema 的故事卡 JSON。
3. Agent 执行 `python3 scripts/manage_cards.py add ...` 完成本地校验与入库。

因此，宿主产品不需要兼容 Codex 的命令行参数，也不需要暴露独立模型 API。没有 Skill 发现机制时，把本目录放进项目上下文并显式要求读取 `SKILL.md` 即可。

## 可选的工作台生成适配器

只有网页工作台中的“生成故事”按钮和 `manage_cards.py generate` 需要这一层。

设置：

```bash
export CIHUA_GENERATOR_COMMAND="your-agent-wrapper"
export CIHUA_GENERATOR_NAME="your-agent"
python3 scripts/server.py --open
```

`CIHUA_GENERATOR_COMMAND` 会被按命令与参数解析并直接执行，不经过 shell。适配器应：

- 从标准输入读取完整生成提示词。
- 只在标准输出返回故事卡 JSON，或者把 JSON 写入 `CIHUA_OUTPUT_PATH`。
- 在宿主 Agent 自己的安全与登录机制内调用模型。
- 返回非零退出码并在标准错误输出简短原因，以便工作台展示失败信息。

执行时词话还会提供以下环境变量：

- `CIHUA_OUTPUT_PATH`：建议写入的临时 JSON 路径。
- `CIHUA_OUTPUT_SCHEMA`：输出 schema 的绝对路径。
- `CIHUA_SKILL_ROOT`：Skill 根目录。
- `CIHUA_LANGUAGE`：`en` 或 `es`。
- `CIHUA_WORDS_JSON`：目标词 JSON 数组。

提示词本身已包含生成规范与完整 schema，所以只会读 stdin 的简单 Agent CLI 也能接入。适配器不要把凭据写入词话目录，也不要上传 `data/` 中的学习记录。

## 兼容回退

未设置 `CIHUA_GENERATOR_COMMAND` 时，如果系统存在 `codex` 命令，工作台会使用原有 Codex CLI 路径；否则会提示用户在当前 Agent 对话中直接生成并通过 `add` 入库，或自行配置适配器。这个回退用于保持旧环境可用，不代表词话依赖 Codex。

## 可选的生图适配器

工作台会先调用 `/api/capabilities` 探测能力：本机 Codex CLI 明确启用 `image_generation` 时，直接使用 Codex 内置 ImageGen；使用通用 Agent 适配器时，必须另外配置生图命令，否则页面会禁用配图开关。

```bash
export CIHUA_IMAGE_GENERATOR_COMMAND="your-image-agent-wrapper"
export CIHUA_IMAGE_GENERATOR_NAME="your-image-agent"
```

生图适配器从标准输入读取 `image_prompt`，并把 PNG 写入 `CIHUA_IMAGE_OUTPUT_PATH`。同时可读取：

- `CIHUA_IMAGE_PROMPT`：故事配图提示词。
- `CIHUA_IMAGE_OUTPUT_PATH`：必须写入的 PNG 绝对路径。
- `CIHUA_CARD_ID`：故事卡 ID。
- `CIHUA_SKILL_ROOT`：Skill 根目录。

可以用 `CIHUA_DISABLE_IMAGE_GENERATION=1` 强制关闭生图。生图运行失败只会保留默认插画，不会删除或判定故事卡生成失败。
