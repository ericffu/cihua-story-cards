# 随机词库来源

## 英语：CET-4 与 IELTS

词话的 CET-4 与 IELTS 随机词库由 [ECDICT](https://github.com/skywind3000/ECDICT) 的考试标签生成。

- 上游版本：`bc015ed2e24a7abef49fc6dbbb7fe32c1dadaf8b`
- 上游许可：MIT License
- 使用字段：`word`、`phonetic`、`translation`、`tag`、`bnc`、`frq`
- 过滤规则：仅保留带 `cet4` 或 `ielts` 标签、含中文释义的单个英文字词；统一为小写并去重。
- 产品显示使用“大学英语四级词库”和“IELTS 雅思词库”，不宣称复刻或收录任何商业出版物。

重新生成：

```bash
python3 scripts/build_vocabulary_sources.py \
  --source /absolute/path/to/ecdict.csv \
  --output assets/vocabulary
```

## 西班牙语：基础词汇

西语随机词库的候选词来自 [doozan/spanish_data](https://github.com/doozan/spanish_data) 中的 `frequency.csv`。该文件的频率数据归属 [FrequencyWords](https://github.com/hermitdave/FrequencyWords)，按 CC BY-SA 3.0 提供。

- 本地词库代码：`spanish-basic`
- 上游文件：`frequency.csv`
- 上游许可：CC BY-SA 3.0
- 当前策展日期：2026-08-18
- 筛选规则：保留适合初学者、能自然进入短故事的常用内容词 lemma；排除冠词、介词等高频功能词，以及过于生僻或歧义过强的形式。
- 本地增补：词性与简明中文学习释义由阿泽 / Codex 协作整理。
- 产物：`assets/vocabulary/spanish-basic.json`，其中保留来源、许可、策展说明与顺序字段。

重新生成：

```bash
python3 scripts/build_spanish_vocabulary.py
```

这个 315 词集合是面向“随机抽词编故事”的基础内容词集合，不宣称等同于官方 CEFR 分级词表。
