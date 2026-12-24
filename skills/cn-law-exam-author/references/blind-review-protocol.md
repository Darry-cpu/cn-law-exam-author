# 独立子 Agent 盲审协议（blind-review-protocol）

## 1. 为什么必须硬隔离

出题 Agent（Author）在生成题目后若在同一上下文内“遮住答案重答”，会受到前文强锚定，无法发现双解、漏前提事实或题干剧透。因此必须由**无历史上下文的独立子 Agent（Blind Solver）**执行 L2 盲审。

## 2. 允许传入 Blind Solver 的输入（白名单）

仅允许传入以下字段：
- `id`、`mode`、`question_type`、`topic_id`、`situation_dates`、`knowledge_cutoff`
- `stem`、`options`（仅 `key` 与 `text`，**严禁传 `is_correct` 与 `rationale`**）、`sub_questions`
- 本题锁定的 `evidence_refs` 对应的**法源原文摘录**

**严禁传入**：`answer`、`reasoning`、`rubric`、`material_refs`、`rewrite_note` 或任何辅导书内容。

## 3. Blind Solver 输出格式与放行判定

要求 Blind Solver 对每道题独立输出 JSON：
- `id`
- `solver_answer`（数组）
- `is_unique_answer`（布尔值）
- `missing_facts`（列出任何导致双解或无法唯一判定的缺失事实，无则空数组）
- `difficulty_rating`（1–5 整数：1=直白法条复述送分题，2=法考基础题，3=标准法考中档双跳题，4=法考高难嵌套题，5=极难跨科综合题）
- `is_trivial_statute_recital`（布尔值：是否为一眼秒杀、缺乏案情嵌套的直白法条复述题）
- `quality_flags`（是否发现事实与法律评价混写、绝对词泄密、长度异常或争议点未拦截）
- `brief_reasoning`（仅凭所给法源的独立推导）

**放行条件**：
1. 客观题：`solver_answer == candidate_answer` 且 `is_unique_answer == true` 且 `missing_facts` 为空；
2. 难度对齐（`bar_exam_mock` 模式）：标为 `medium` 或 `hard` 的题目若被盲审判定 `is_trivial_statute_recital == true` 或 `difficulty_rating <= 1`，须打回加压（增加嵌套要件或跨维度干扰项）后重审；
3. 主观题：Blind Solver 的独立结论与核心规范路径覆盖标准答案关键点，且无致命事实缺失；
4. 若任一条件不满足，将 `review_status` 置为 `rejected`，记录 `rejection_reasons`，退回 Author 修订后重跑 L1 与 L2。
