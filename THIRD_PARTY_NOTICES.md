# Third-party notices

词话包含经过筛选或整理的第三方词频与词典数据。项目自身代码和品牌素材的许可证应在正式发布前另行声明。

## ECDICT

- 项目：https://github.com/skywind3000/ECDICT
- 使用版本：`bc015ed2e24a7abef49fc6dbbb7fe32c1dadaf8b`
- 许可：MIT License
- 用途：生成 CET-4 与 IELTS 本地随机词库。
- 修改：仅保留指定考试标签、中文释义与必要学习字段，并统一小写、去重。

ECDICT 的版权声明与 MIT 许可全文保存在 [`references/ECDICT-LICENSE.txt`](references/ECDICT-LICENSE.txt)。

## FrequencyWords / spanish_data

- FrequencyWords：https://github.com/hermitdave/FrequencyWords
- 上游整理项目：https://github.com/doozan/spanish_data
- 上游文件：`frequency.csv`
- 许可：[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)
- 用途：提供基础西语候选词的频率顺序。
- 修改：筛选适合初学者故事创作的内容词；排除高频功能词、生僻或歧义过强的形式；由阿泽 / Codex 协作补充词性和简明中文学习释义。

派生词库位于 `assets/vocabulary/spanish-basic.json`，并在文件元数据中保留来源、许可、策展日期与修改说明。
