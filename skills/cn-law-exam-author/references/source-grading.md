# 材料分级、用途绑定与权限规则（source-grading）

## 1. 来源类型与合法用途映射（L1 脚本强校验）

| `source_type` | 允许的 `usage` | 允许进 `evidence_refs`？ | 关键禁令 |
| --- | --- | --- | --- |
| `syllabus` | `scope_lock` | 否（仅定范围，答案仍靠法源） | 仅见出版说明不算核到全文；未核目标年正式大纲时须标明基准年预研 |
| `prep_core`（九大本） | `knowledge_structure` | **严禁** | 不可扩范围；不可替代法源（实测 2026 民法九大本存在 p424 口头保证/共同保证平均分担与现行法冲突、p252 留置权笔误） |
| `prep_case_guide`（案例分析指导用书） | `case_design` | **严禁** | 不照搬原案/解析/评分；不将书中案例标为真题或司法案例；注意该书默认不考虑时间效力 |
| `official_past_exam` | `style_calibration` | **严禁** | 仅 2002–2017 对到官方公开原件者可标此型 |
| `recalled_past_exam` | `style_calibration` | **严禁** | 2018–2025 回忆版严禁标为官方题；整理者解析不代表现行法 |
| `institution_mock` / `original_mock` | `style_calibration` / `reference_only` | **严禁** | 严禁复刻；只换人名/金额/场景退回 |
| `unknown` | `reference_only` | **严禁** | 权限或出处不明，不得进入生成流程 |

## 2. 跨年度使用红线

- 2026 年九大本与案例分析指导用书仅作为 2026 年辅导参考。
- 用于 2027 年或其他年份时，必须逐项对齐目标年度正式大纲；目标年正式大纲未发布前，须将 `is_preresearch: true` 并显式标明 `baseline_year: 2026`，严禁宣称符合目标年。
- 辅导书与大纲不一致时以大纲为准；辅导书与适用法源不一致时以核验过的适用法源为准并记下差异。

## 3. 权限隔离

- 每条材料记录均须分别标注 `allow_tagging`、`allow_external_model`、`allow_citation`、`allow_distribution`。
- 含第三方水印/群聊标识的扫描/OCR 电子版：`allow_distribution: false`，严禁上传全本或分发原文，仅存放在 Skill 目录之外的本地工作区。
