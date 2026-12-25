# 大批量组卷分块与并行盲审协议（batch-orchestration）

当单次出题规模较大（例如 **≥ 15 题**，或法考标准大卷 **20 单选＋10 多选＋5 不定项＋3 案例＝38 题**）时，严禁在单轮输出中一次性硬塞全部题目，以免导致上下文截断、干扰项变水、法条核验遗漏或盲审注意力衰减。

## 1. 五阶段分块流水线

1. **阶段 A：全卷蓝图与考点分配矩阵（Topic Matrix）**
   - 先制定 `blueprint.json` 与全卷考点分配表，把 38 题（或更多）的 `topic_id`、`question_type`、拟改编真实案例与核心法源提前排布，确保全卷考点零撞车、不重复考查同一要件组合。
2. **阶段 B：集中拉齐现行法源证据包与真实案例池**
   - 按考点矩阵，批量调用 `pkulaw-search`（`get_law_article` / `get_law_articles_by_range` / `verify_law_citations` / `search_cases_by_keyword`），一次性补齐 `verified_evidence_store.json` 与真实案例池。
3. **阶段 C：按题型分块生成与落盘合并**
   - 建议每块 **8–10 道客观题** 或 **2–3 道案例题**，逐块生成并写入 `pilot/chunks/`，完成后由脚本合并为统一的 `questions.json`：
     - `chunk_single_1.json`（单选 1–10）、`chunk_single_2.json`（单选 11–20）
     - `chunk_multi.json`（多选 1–10，每题 2–4 个正确项）
     - `chunk_indefinite.json`（不定项 1–5，支持以 `case_group_id` + `shared_stem` 共用 1–2 个小案情，每题 1–4 个正确项）
     - `chunk_cases.json`（案例分析 1–3，优先改编自真实案例）
4. **阶段 D：全卷统一 L1 校验＋并行 L2 独立盲审**
   - 合并后先跑一次全量 `validate_exam.py`，确保跨块零重复、零双链污染、零多选/不定项答案数违规；
   - 按题型将脱敏盲审包拆分为 3–4 份（单选包、多选＋不定项包、案例包），**并行调起多个无历史上下文的 Blind Solver 子 Agent** 同时独立盲审，汇总全部盲审意见统一修订后再复跑 L1。
5. **阶段 E：整卷白名单导出与自动化防泄题断言**
   - 运行 `export_docx.py --release-mode formal` 一次性输出全卷三类独立 Word 文档（完整支持全部 9 类题型：单选、多选、不定项、名词解释、概念辨析、法条评析、简答、案例分析、论述），自动复验 L1/L2 并完成学生卷防泄题断言。

## 2. 不定项选择题共用案情字段约定

法考不定项选择题常由 1 段共享案情引出 2–5 道小题。可在题目 JSON 中填写：
- `case_group_id`（如 `"IND_CASE_01"`）：同组小题共享同一案情编号；
- `shared_stem`：仅在同组第 1 小题（或每题均填相同文本，`export_docx.py` 自动去重只印一次）提供共享案情材料，各小题 `stem` 仅写具体设问。
