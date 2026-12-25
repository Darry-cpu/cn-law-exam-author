# 三时间字段、跨施行日核验与争议拦截（time-validity）

## 1. 三个时间字段分开核验

1. **`material_year`（材料年份）**：仅用于溯源，不决定本题适用法。
2. **`knowledge_cutoff`（考试知识截止日）**：按目标年度正式公告或课程指定填写；未明确时填 `TBD_CONFIRM` 单列待确认，**严禁拿大纲发布日期代填**。
3. **`situation_dates`（案情关键时点）**：按争点记录签约、履行、担保设立、违约等关键事件日期（`YYYY-MM-DD`）。

## 2. 只考现行法与生效逻辑（L1 强校验，不建旧法库）

本 Skill **只考现行有效法律规则（`status == "in_force"`），不建旧法库**。对每道题的每条 `evidence_refs` 必须同时满足：
- **禁止旧法与提前适用**：拦截 `status` 为 `repealed` / `amended` / `not_yet_effective` 或存在 `expiry_or_replaced_date` 的条文，且 `effective_date <= knowledge_cutoff`。
- **关键日期齐全且不早于施行日**：`situation_dates` 不能为空、每个关键事件须有有效 `YYYY-MM-DD` 日期，且案情最早关键日期必须 `>= effective_date`（确保规则在案情发生时已生效）。

## 3. 检索与本地法源缓存（Verified Evidence Store）

- 主检索通道为本机北大法宝 MCP（`pkulaw-search`）；只拉取现行有效版本（`status == "in_force"`）逐字原文与施行日，严禁凭摘要或记忆入库。
- MCP 不可用或遇冷门规范时，可从国家法律法规数据库（`flk.npc.gov.cn`）、最高法官网（`court.gov.cn`）或条约库（`treaty.mfa.gov.cn`）人工补证逐字原文。
- 已核验条文写入工作区 `verified_evidence_store.json`（含版本、文号、公布/施行日、官方或法宝链接、`verified_at` 与逐字原文摘录），同批次复用。

## 4. 案例层级分类

- `spc_guiding_case`（最高法指导性案例）、`spc_reference_case`（人民法院案例库参考案例）、`typical_case`（典型案例）、`ordinary_judgment`（普通裁判）严格分型。
- 严禁把参考案例升格为指导性案例，严禁用案例摘要替代法定规则。

## 5. 学说争议与实务分歧拦截（Controversy Gate）

- `settled`：有明确法条、司法解释或最高法指导性案例定论 → 可入法考单选、多选与主观题。
- `minor_debate`：通说明确、仅存个别少数说 → 法考单选须紧扣现行实定法/司法解释表述避免歧义；主观题可注明通说。
- `viewpoint_showcase`：真题经典“观点展示”考点（如刑法认识错误/偶然防卫）→ 客观题必须在题干显式给定立场前提（如“按照具体符合说”）并填写 `viewpoint_alignment`；主观题按两说自洽度给分。
- `active_controversy`：法源留白且存在激烈学说/实务分歧 → **L1 强制拦截进入法考客观题**；本科期末主观题允许使用，但评分表须给出通说与少数说/替代论证给分规则。
