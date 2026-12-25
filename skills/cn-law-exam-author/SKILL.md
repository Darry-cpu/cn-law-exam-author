---
name: cn-law-exam-author
description: "Author, verify, blind-review, and export China National Uniform Legal Profession Qualification Exam (法考) mock questions and undergraduate law final exam papers (法学本科期末试卷) with strict legal-source verification, temporal validity checks, anti-duplication, and leak-free Word export. Use when the user asks to 出法考题, 出法学本科期末卷, 组卷, 生成法律模拟题, 制定法学评分表, or 审校法考/法学题库. Do NOT use for answering general legal questions, solving an existing exam question for a student, or plain statutory lookup."
version: 1.0.1
---

# 法考全18科模拟与法学本科期末出题（cn-law-exam-author）

覆盖 **2026 年国家统一法律职业资格考试全部 18 门官方科目**（7 大模块化开源知识包）及全法学本科课程（9 类题型）。本 Skill 将法源校验、指纹防篡改、盲审脱敏与防泄题导出全部下沉为**确定性 Python 脚本**，确保低 Token 消耗且弱模型亦能稳定产出高质真题水准试卷。

## 6 条硬红线（脚本强拦截，不可绕过）

1. **现行法零幻觉**：调用本机北大法宝 MCP（`pkulaw-search`）逐字取现行法条（`status == "in_force"`、`verbatim_quote: true`、精确条号与详情链接），严禁凭记忆默写；引文缺失或写错（含“第X条之一/之二”）一律拦截。
2. **只考现行法、不建旧法库**：正法科目严禁废止/已修改/未生效法规；`situation_dates` 必填且最早日期 `>= effective_date`（仅中国法律史 `theory.history.*` 可用 `historical_legal_source` 古代法典史料）。
3. **双链分离**：辅导书、历年真题、本科课件只能入 `material_refs`，**严禁**入 `evidence_refs`。
4. **争议与质量护栏**：开放争议（`active_controversy`）严禁入法考客观题；观点展示（`viewpoint_showcase`）须在题干明示学说前提；选项须字数均衡、不写裸条号、不靠全员绝对词送分、题干不剧透定性。
5. **真隔离盲审＋指纹防篡改**：必须用 `exam_kit.py mask` 机械脱敏，交由**无历史上下文子 Agent** 独立作答，再用 `exam_kit.py stamp` 核验答案一致性并写入 `reviewed_fact_hash`；改关键事实或答案未重审一律双拦截。
6. **正式卷与试制稿硬分流**：`export_docx.py --release-mode formal` 强制先过全量 L1 校验＋L2 盲审门禁；未审完仅许 `--release-mode trial` 导出带警示试制稿。学生卷全 XML 防泄题，教师卷必附法条版本、文号、施行日、官方/法宝链接与原文。所有运行产物存放在 Skill 目录之外的工作区。

## 首次使用提示（仅首次或未建私库时简短告知）

用 3 句话告知用户：**已内置 2026 法考全 18 科开源知识骨架，零配置直接开箱出题**；另可选两种进阶私库：① **法考增强私库**（挂载个人指导书/真题 PDF：`build_local_index.py --guides-dir ... --past-exams-dir ...`）；② **本科课程私库**（挂载本校大纲/课件 PDF/DOCX/MD/TXT：`build_local_index.py --course-dir ... --course-name "<课名>"`）。

## 极简 5 步流水线（脚本托底，省 Token 防出错）

> **省 Token 原则**：按需只读 1–2 份相关 `references/*.md`，切勿一次性通读全部参考文档；每次出题必须从 `exam_kit.py scaffold` 或标准 Schema 起步，避免拼错字段名。

### Step 1：按科召回考点与陷阱 DNA（默认精简输出）
```powershell
python "<skill_dir>/scripts/query_corpus.py" --subject <科目或卷一/卷二> --keyword "<考点词>"
```
- 快速专项只问 3 项（模式、基准年/课程范围、专题题量）；正式大卷（≥15 题）按需读 `references/batch-orchestration.md` 分块并行；本科期末读 `references/undergrad-course-adaptation.md`。
- 初次建工作区可直接生成标准空样板防拼写错：`python "<skill_dir>/scripts/exam_kit.py" scaffold --mode <bar_exam_mock|undergrad_final> --out-dir "<ws>"`。

### Step 2：核验现行法源与真案，编写试题
- 用 `pkulaw-search` 的 `get_law_article` / `get_law_articles_by_range` 拉现行逐字原文、版本号、施行日与链接，写入 `<ws>/verified_evidence_store.json`；法考模式用 `search_cases_by_keyword` + `recognize_case_numbers` 检索真案脱敏改编（绝不编造假案号，未查到诚实标 `synthetic_fallback`）。
- 成题后用 `verify_law_citations` 终检引文，落盘 `<ws>/questions.json`（每道客观题四选项字数尽量均衡、逐项写清 A/B/C/D 对错理由，题干只叙客观事实）。

### Step 3：L1 确定性校验（含弱模型质量护栏）
```powershell
python "<skill_dir>/scripts/validate_exam.py" --questions "<ws>/questions.json" --materials "<ws>/materials.json" --evidence "<ws>/verified_evidence_store.json" --blueprint "<ws>/blueprint.json" --strict-syllabus --strict-quality
```
未返回 `PASS` 按每条 `-> 修复：` 提示原地改完重跑。

### Step 4：机械脱敏 → 独立子 Agent 盲审 → 机械落盘指纹
1. **机械脱敏（防泄答案）**：
```powershell
python "<skill_dir>/scripts/exam_kit.py" mask --questions "<ws>/questions.json" --evidence "<ws>/verified_evidence_store.json" --out "<ws>/blind_input.json"
```
   （大卷可加 `--chunk-size 10` 自动拆分并行盲审）
2. **独立盲审**：用 `invoke_subagent` 启动无历史上下文子 Agent，**仅允许其读取 `blind_input.json`**，严禁读 `questions.json`，输出 JSON 数组（含 `question_id, solver_answer, is_unique_answer, missing_facts, difficulty_rating, is_trivial_statute_recital, quality_flags, brief_reasoning`）保存至 `<ws>/blind_report.json`。
3. **机械核验并写指纹**：
```powershell
python "<skill_dir>/scripts/exam_kit.py" stamp --questions "<ws>/questions.json" --blind-report "<ws>/blind_report.json"
```
   有 `rejected` 项则按 `rejection_reasons` 修订并重跑 Step 3–4。

### Step 5：正式出卷或试制稿导出
```powershell
python "<skill_dir>/scripts/export_docx.py" --questions "<ws>/questions.json" --blueprint "<ws>/blueprint.json" --evidence "<ws>/verified_evidence_store.json" --materials "<ws>/materials.json" --out-dir "<ws>/exports" --release-mode formal --strict-syllabus
```
未审完时改传 `--release-mode trial` 仅导试制稿。

## 按需参考索引（仅按场景懒加载）

- 环境体检：`scripts/doctor.py` ｜ 全18科知识包：`knowledge/*_syllabus_2026.json`、`knowledge/*_exam_dna.json`
- 法源与时效：`references/statutory-verification-protocol.md`、`references/time-validity.md`、`references/source-grading.md`
- 风格与案例：`references/bar-exam-style-calibration.md`、`references/real-case-adaptation.md`、`references/item-quality-rules.md`
- 本科与评分：`references/undergrad-course-adaptation.md`、`references/rubric-guide.md`
- 盲审与大卷：`references/blind-review-protocol.md`、`references/batch-orchestration.md`
- 回归验证：`tests/run_regressions.py`
