---
name: cn-law-exam-author
description: "Author, verify, blind-review, and export China National Uniform Legal Profession Qualification Exam (法考) mock questions and undergraduate law final exam papers (法学本科期末试卷) with strict legal-source verification, temporal validity checks, anti-duplication, and leak-free Word export. Use when the user asks to 出法考题, 出法学本科期末卷, 组卷, 生成法律模拟题, 制定法学评分表, or 审校法考/法学题库. Do NOT use for answering general legal questions, solving an existing exam question for a student, or plain statutory lookup."
version: 1.0.0
---

# 法考全科目模拟与法学本科期末出题（cn-law-exam-author）

本 Skill 现已完整覆盖 **2026 年国家统一法律职业资格考试全部 18 门官方科目**（7 大模块化开源知识包：广义民商法6科、刑法、刑事诉讼法、行政法与行政诉讼法、民事诉讼法与仲裁制度、理论法5科、三国法3科）及全法学本科课程，用于在**严格现行法源核验、三时间字段分离、独立子 Agent 盲审与白名单防泄题导出**的工程闭环下，原创命制单科专项、法考卷一/卷二/主观题整卷与本科期末试卷，并输出三类独立产物：学生卷（Word）、教师答案与评分表（Word）及内部审校记录（JSON/Word）。

## 硬红线（绝不可跳过）

1. **法源 100% 真实可靠（零幻觉铁律）**：沿用本机已接好的北大法宝 MCP（`pkulaw-search`）逐字核验官方条文原文（`verbatim_quote: true`、`source_url` 须为具体详情页），严禁凭模型记忆默写，引文缺失或写错一律拦截。
2. **只考现行法，不建旧法库**：本 Skill 仅命制现行有效法律规则（`status == "in_force"`），不建旧法库；所有 `situation_dates` 关键日期必须齐全且不早于所引法条施行日（`effective_date <= 案情最早关键日期 <= knowledge_cutoff`）。
3. **双链绝对分离**：辅导用书（`prep_core` / `prep_case_guide`）、历年题与本科课件只能进入素材链 `material_refs`，**严禁**填入证据链 `evidence_refs`。一切标准答案必须脱离辅导书、仅凭核验的现行法源复现。
4. **争议点三档对齐（Controversy Gate）**：司法解释/指导性案例/案例库已定调的考点严格对齐现行主流口径；真题经典的“观点展示”题（`viewpoint_showcase`）须在题干显式给定立场前提；无定调开放争议（`active_controversy`）严禁进入法考客观题。
5. **真实案例优先改编（法考模式）**：法考案例题与高阶单选优先改编自真实司法裁判并按现行法重新核验结论；**严禁编造假案号**，未检索到合适真案时诚实标为 `synthetic_fallback`。
6. **独立盲审硬隔离＋改事实必重审**：严禁同一上下文“遮住答案重答”。必须由无历史上下文的独立子 Agent（Blind Solver）仅凭 `题干 + 选项 + 锁定的证据包` 独立重做，通过后写入 `reviewed_fact_hash`；**改了关键事实却没重审，L1 与正式出卷门禁直接拦截**。
7. **复核通过才正式出卷，没审完只出试制稿**：`export_docx.py --release-mode formal` 强制校验全卷已通过独立盲审且指纹新鲜；未审完仅允许 `--release-mode trial` 导出带警示的试制稿。学生卷按白名单导出并过防泄题断言；教师卷强制附每条法源的**版本、施行日、官方/法宝核验链接与原文**。
8. **静动态目录隔离**：原题文件、有权限的样本、本地已核验法源缓存、批次蓝图与成卷产物全部存放在**运行态工作区**（Skill 目录之外），严禁写入本 Skill 目录。

## 首次使用引导（安装后首次触发提示）

当检测到用户为首次使用（或运行 `doctor.py` 显示尚未挂载本地私有索引）时，在开题前用简短 3–5 句话告知用户：**当前已内置 2026 法考全 18 科（7 大知识包）开源知识骨架与高频命题 DNA，零配置即可直接开箱出单科或卷一/卷二/主观题整卷**；同时提供**两种可选进阶方案**（不强制，老用户或已挂载索引时不再重复打扰）：
1. **进阶方案 A｜法考本地增强私库**：若本地存有个人学习用全套 9 册指导用书、案例分析指导用书上下册或历年真题 PDF，可运行 `scripts/build_local_index.py --guides-dir ... --past-exams-dir ...` 一键构建私有索引，解锁全 9 册九大本按页切片、官方案例结构召回与历年真题防撞车查重。
2. **进阶方案 B｜法学本科课程个性化私库**：若用于高校本科课程出题/复习，只需把课程教学大纲、教师 PPT 讲义（PDF/DOCX/MD/TXT）、指定教材或往届本校期末卷放入本地目录，运行 `scripts/build_local_index.py --course-dir ... --course-name "<课程名>"`，即可严格锁定课堂章节与任课教师学派倾向，生成名词解释、概念辨析、法条评析、简答、案例与论述全题型期末卷。

## 交互入口：快慢双通道

不要一上来抛出 10 个字段的表单：

- **快速通道（专项练习 / 试制）**：只追问 3 个核心槽位——① 考试模式（`bar_exam_mock` 或 `undergrad_final`）、② 基准年或课程范围、③ 专题与题量；其余字段用默认蓝图模板补齐并在产物中显式标明「采用默认蓝图」，仍全量执行法源核验、L1 校验与 L2 盲审。
- **正式通道（正式模拟卷 / 期末卷）**：按 `schema/blueprint.schema.json` 补齐全部必填项（含大纲/章节、开闭卷、时长、总分、题型权重、知识截止日）后再开题；缺关键条件时先交示例蓝图，不宣称正式命题设置。
- **大批量组卷支持（≥ 15 题 / 标准大卷如 20 单选＋10 多选＋5 不定项＋3 案例）**：必须读取 `references/batch-orchestration.md`，采用「全卷考点矩阵 → 批量拉法源与真案 → 按题型分块生成 → 全卷统一 L1 校验 → **多子 Agent 并行盲审** → 一键整卷导出」流水线，避免单轮硬塞导致降质或截断。

## 标准工作流（6 步状态机）

### Step 1：环境自检、语料召回与锁定蓝图
- 首次使用或遇到报错时，运行 `python "<skill_dir>/scripts/doctor.py"` 确认环境与知识骨架就绪。
- **强制语料锚定（防止脱离大纲与真题）**：每次开题前必须运行语料检索脚本召回 2026 官方大纲考点、高频命题 DNA（陷阱/事实变量/辅导书勘误警示）及（若本机已建私库）指导案例结构、九大本页码与历年真题风格样例：
  ```powershell
  python "<skill_dir>/scripts/query_corpus.py" --subject <刑法|刑诉|行政法|民法|商法|知产|经济法|环境法|劳动法|民诉|理论法|三国法|卷一|卷二> --keyword "<考点词>"
  ```
  - 无本地私有 PDF 索引时，脚本自动平滑使用内置开源 `knowledge/` 全 18 科（7 大知识包）知识骨架，零配置开箱即用；
  - 有本地私有 PDF 索引且需翻阅九大本扫描页时，可用 `--slice-chapter "<章名关键词>" --slice-out "<工作区临时切片.pdf>"` 按页码切出 3–8 页视觉精读。
  - **本科课程个性化私库**：若用户提供任课教师大纲、课件 PPT（PDF/DOCX/MD/TXT）、指定教材或往届本校期末卷，可用 `build_local_index.py --course-dir "<课程资料目录>" --course-name "<课程名>" --out-db "<工作区>/index/course.sqlite"` 建课程专属私库，再用 `query_corpus.py --course-only --private-index ...` 精准锚定课堂重点。
- 读取 `references/source-grading.md`，在工作区登记本次使用的 `materials_inventory.json`。
- 区分官方公开题、回忆版、机构金题、大纲（`syllabus`）、九大本（`prep_core`）、案例分析指导用书（`prep_case_guide`）以及本科专属素材（`course_syllabus`、`lecture_slides`、`textbook_chapter`、`past_course_exam`）；未核书目留空标待核，权限不明不送入生成。
- 仅在 `bar_exam_mock` 模式下加载法考大纲与辅导书规则；`undergrad_final` 模式读取 `references/undergrad-course-adaptation.md`，以课程章节、教师讲义重点和学习目标为界，支持名词解释/概念辨析/法条评析/简答/案例/论述全题型，不照搬法考大纲。

### Step 2：锁定现行法源证据包（Verified Evidence Store）
- 读取 `references/statutory-verification-protocol.md` 与 `references/time-validity.md`，**只考现行有效法，不建旧法库**。
- 优先调用本机已接好的 `pkulaw-search` MCP（`get_law_article` / `get_law_articles_by_range` 获取逐字原文、版本号、施行日与官方/法宝链接，成题后用 `verify_law_citations` 做防幻觉终检），严禁凭记忆默写条文，查不到原文即中止放行。
- 对每个考点完成 `controversy_status` 判定（`settled` / `minor_debate` / `viewpoint_showcase` / `active_controversy`）。

### Step 3：原创命题与两层防重
- 读取 `references/item-quality-rules.md`（单选干扰项反模式、事实与法律评价分离）；`bar_exam_mock` 模式同时读取 `references/bar-exam-style-calibration.md`（真题风格与争议三档对齐）与 `references/real-case-adaptation.md`（真实案例五步改编法）；若含主观题，同时读取 `references/rubric-guide.md`（IRAC / 请求权基础阶层与开闭卷差异）。
- 法考模式下，先调用 `pkulaw-search` 的 `search_cases_by_keyword` / `search_cases`（优先按 `case_grade` 筛指导性案例、参考案例、公报/典型案例）检索真实案例，并用 `recognize_case_numbers` 核验案号真伪，再按五步法脱敏改编。
- 先锁定 `topic_id`、`legal_elements`、`fact_variables`、`situation_dates` 和 `evidence_refs`，再编写 `stem`、`options`、`answer`、`reasoning` 与 `rubric`，落盘为工作区 `questions.json`（格式见 `schema/question.schema.json`）。

### Step 4：L1 确定性脚本门禁
- 运行校验器（零外部依赖，失败即退回修改；法考大卷可加 `--strict-syllabus` 强拦截超纲法规）：
```powershell
python "<skill_dir>/scripts/validate_exam.py" --questions "<workspace>/questions.json" --materials "<workspace>/materials_inventory.json" --evidence "<workspace>/verified_evidence_store.json" --blueprint "<workspace>/blueprint.json"
```
必须返回退出码 `0`（`PASS`）。

### Step 5：L2 独立子 Agent 盲审（Blind Solver）
- 读取 `references/blind-review-protocol.md`。
- 使用 `invoke_subagent` 启动无历史上下文的独立子 Agent，仅传入脱去答案与解析后的 `题干 + 选项 + 锁定的证据包`。
- 核对：盲审答案与候选答案完全一致、单选无双解/无解、无关键事实缺失、无事实与法律评价混写；**法考模式同步核对 `difficulty_rating`（1–5）与 `is_trivial_statute_recital`，杜绝把一眼秒杀的直白法条复述题混充中高难真题**。将盲审结论写入 `blind_review` 字段，未通过项直接打回重写并重跑 Step 4。

### Step 6：正式出卷 / 试制稿分流导出与防泄题断言
- **复核全部通过后（正式出卷）**：
```powershell
python "<skill_dir>/scripts/export_docx.py" --questions "<workspace>/questions.json" --blueprint "<workspace>/blueprint.json" --evidence "<workspace>/verified_evidence_store.json" --materials "<workspace>/materials_inventory.json" --out-dir "<workspace>/exports" --release-mode formal
```
- **尚未完成独立盲审复核时（仅出试制稿）**：改传 `--release-mode trial`，产物自动标明 `_试制稿` 与警示语。
脚本自动生成 3 个独立 Word 文件（白名单学生卷、附法条版本与官方/法宝链接的教师卷、内部审校记录），并在导出后自动清除学生卷元数据/批注/修订/隐藏文字，执行敏感词防泄题断言。

## 参考文档索引（按需加载）

- 内置全 18 科开源知识骨架（7 大知识包开箱即用）：`knowledge/*_syllabus_2026.json`、`knowledge/*_exam_dna.json`（涵盖 `civil_commercial`、`criminal`、`criminal_procedure`、`administrative`、`civil_procedure`、`theory`、`international`）
- 环境自检与语料检索脚本：`scripts/doctor.py`、`scripts/query_corpus.py`、`scripts/build_local_index.py`
- 零幻觉法源 100% 核验协议：`references/statutory-verification-protocol.md`
- 材料分级与权限规则：`references/source-grading.md`
- 三时间字段与跨施行日核验：`references/time-validity.md`
- 命题质量红线与干扰项反模式：`references/item-quality-rules.md`
- 主观题评分表与开闭卷规范：`references/rubric-guide.md`
- 法考真题风格、难度配比与争议观点对齐：`references/bar-exam-style-calibration.md`
- 法学本科课程个性化适配与全题型规范：`references/undergrad-course-adaptation.md`
- 真实案例优先改编规范：`references/real-case-adaptation.md`
- 独立子 Agent 盲审协议：`references/blind-review-protocol.md`
- 大批量组卷分块与并行盲审：`references/batch-orchestration.md`
- 白名单字段清单：`templates/export-whitelist.json`
- 全量回归测试：`tests/run_regressions.py`
