# cn-law-exam-author｜中国法考全18科模拟与法学本科期末命题 Skill（v1.0.1）

一个面向 **AI Coding / Agent 客户端**（Antigravity、Claude Code、Codex、Cursor 等）的轻量、工程化中国法学全科目命题 Skill：完整覆盖 **2026 年国家统一法律职业资格考试全部 18 门官方科目**（支持单科专项、法考客观题卷一/卷二、主观题跨科整卷与 38 题+大卷分块并行出题）及**全法学本科期末试卷**（闭卷/开卷、IRAC/请求权基础评分表），自带 **L1 确定性代码门禁 + L2 独立子 Agent 盲审 + 学生卷白名单防泄题 Word 导出**。

---

## 核心特性

1. **全 18 科开箱即用（小白零配置也能出高质全科目法考题）**
   - 内置 `knowledge/` **7 大模块化开源知识包**，100% 覆盖 **2026 年司法部官方大纲全部 18 门科目**（共 **205 章、798 节、371 部附属法律法规目录**）与 **71 个高频命题 DNA 模块**（陷阱库、事实变量开关、2024–2026 新修法/新司法解释预警与复合案例范式）：
     - `civil_commercial`：**民法、商法、知识产权法、经济法、环境资源法、劳动与社会保障法**（6 科）
     - `criminal`：**刑法**（含《刑修十二》/2025–2026 新司法解释热点）
     - `criminal_procedure`：**刑事诉讼法**（含 2024 五部门排非/庭前会议规程）
     - `administrative`：**行政法与行政诉讼法**（含 2023 新《行政复议法》/2025 新《治安管理处罚法》/2025《政府信息公开解释》）
     - `civil_procedure`：**民事诉讼法与仲裁制度**（含 2025 新修订《仲裁法》/2023 新《民诉法》涉外编）
     - `theory`：**习近平法治思想、法理学、宪法、中国法律史、司法制度和法律职业道德**（5 科，含 2026“十二个坚持”及 2024–2026 新组织/监督/基层自治法）
     - `international`：**国际法、国际私法、国际经济法**（3 科，含《外国国家豁免法》《涉外法律适用法解释（二）》《内地香港民商事判决安排》及 2025 新《对外贸易法》）
   - 不含任何受版权保护的商业辅导书或真题原文，完全合规开源；如果你本地有自己的学习用全套 9 册指导书 / 案例指导书上下册 / 历年真题 PDF，也可用内置 `scripts/build_local_index.py` 一键建本地私有 SQLite 索引进一步增强检索与查重。
2. **只考现行有效法、不建旧法库 + 100% 真实可靠（零幻觉铁律）**
   - L1 代码门禁强制拦截废止旧法（`status != in_force`）、拦截引文缺失或条号/原文不符、拦截关键日期缺失或早于法规施行日、拦截“模型记忆默写法条（`model_memory`）”及泛官网首页敷衍链接；
   - 推荐接入 **北大法宝 MCP（`pkulaw-search`）**（实时逐字取现行法条＋官方/法宝直达链接＋真实司法案例检索）或免费离线 **壹律法条（`china-law-search`）**。
3. **贴近真题风格、难度配比与大纲范围双锁死＋真实案例优先改编**
   - 优先从最高法指导性案例、人民法院案例库参考案例、最高法公报与生效裁判脱敏浓缩改编（严禁编造假案号）；
   - **法考真题难度分级硬门禁**：每题标注 `difficulty`（`easy / medium / hard`）与 `knowledge_hops`（推理跳数），默认按真题难度结构配比（`easy ≤ 20%`, `medium ~50%` 双跳嵌套, `hard ≥ 30%` 跨章综合），L1 拦截虚假标高难度并支持 `--strict-syllabus` 自动核查法规是否超出 2026 官方大纲附录范围，L2 盲审同步对难度打分并打回“一眼秒杀”的直白法条复述题；
   - 三档争议处理（司法定调口径对齐 / 真题“观点展示”显式前提 / 开放争议拦截）。
4. **法学本科课程深度个性化适配（全题型＋教师课件私有建库）**
   - 完整支持本科期末高频全部 **9 类题型**：单选、多选、不定项、**名词解释、概念辨析题、法条评析题、简答题、案例分析题、论述题**；
   - 支持法学院教师/学生用 `--course-dir` 一键导入自己的**课程教学大纲、PPT 课件 PDF、指定教材章节或往届本校期末卷（PDF / DOCX / MD / TXT）**，生成课程专属私有 SQLite 索引并严格锁定任课教师重点与学派倾向，绝不照搬法考大纲。
5. **38 题+大卷支持（如 20 单选＋10 多选＋5 不定项＋3 案例）**
   - 采用“全卷考点矩阵 → 批量拉法源与真案 → 按题型分块生成 → 全卷统一 L1 校验 → 多子 Agent 并行盲审 → 一键整卷导出三类 Word”。
6. **弱模型友好 + 低 Token 消耗 + 三类独立 Word 交付件 + 正式卷/试制稿硬分流**
   - 内置纯标准库防呆脚本 `scripts/exam_kit.py`（`scaffold` 生成精确样板、`mask` 机械脱敏生成零泄露盲审包、`stamp` 机械核验盲审答案并写入防篡改指纹 `reviewed_fact_hash`），配合 L1 弱模型质量护栏（选项长度失衡/裸引法条序号/全员绝对词/字段拼写错误自动拦截）与 `query_corpus.py` 按科按需精简加载，**即使使用较弱/较小的大模型也能稳定产出高质真题水准**；
   - 严格按白名单独立生成 `01_学生卷.docx`、`02_教师答案与评分表.docx`（每条引文强制附**法条版本、发文字号、施行日期、官方/法宝直达核验链接与逐字原文**）、`03_内部审校记录.docx`；
   - **正式卷与试制稿硬分流**：`--release-mode formal` 强制联动运行全量 L1 校验＋L2 独立盲审门禁（核对 `solver_answer == answer` 且关键事实与答案指纹未变动）；未审完仅允许 `--release-mode trial` 导出带警示试制稿；导出后全 XML 扫描正文、表格、页眉页脚与批注，彻底杜绝泄题。

---

## 3 分钟快速上手（小白指南）

> [!TIP]
> **安装后首次使用提示：除默认「零配置开箱即用」外，你还有两种可选进阶方案**
> - **默认开箱即用**：内置 2026 法考全 18 科（7 大知识包）官方大纲骨架＋高频命题 DNA，不准备任何 PDF 也能直接出单科、卷一/卷二或主观题高质量试卷；
> - **进阶方案 A（法考本地增强私库）**：挂载你本地保存的 2026 全套 9 册官方指导书 / 案例指导用书上下册 / 历年真题 PDF，解锁全 9 册九大本按页切片、案例结构召回与历年真题查重；
> - **进阶方案 B（法学本科课程个性化私库）**：挂载本校教学大纲、任课教师 PPT 讲义（PDF/DOCX/MD/TXT）、指定教材或往届期末卷，严格锁课程范围与老师学派立场，支持名词解释/概念辨析/法条评析/简答/案例/论述全题型。
> 安装后运行 `python skills/cn-law-exam-author/scripts/doctor.py` 或首次对话触发本 Skill 时，系统都会主动展示这两种进阶路径供你按需选择。

### 第一步：安装 Skill

将本仓库中的 `skills/cn-law-exam-author` 目录复制到你的 Agent 全局 skills 目录即可：
- **Antigravity**：`~/.gemini/config/skills/cn-law-exam-author`
- **通用 Agent 目录**：`~/.agents/skills/cn-law-exam-author`

### 第二步：安装导出依赖并运行一键体检

校验器、语料检索均只需 **Python 3.9+ 标准库**（零额外依赖）；仅导出 `.docx` Word 试卷需要安装 `python-docx`：

```bash
pip install python-docx
python skills/cn-law-exam-author/scripts/doctor.py
```

看到 `体检结论: READY（可立即出题）` 即表示就绪！

### 第三步：选择你的法源核验通道（三选一）

为保证所涉法律、行政法规、司法解释 100% 真实可靠，建议任选一种方式接通实时法源：
1. **推荐（轻便＋支持真实司法案例）**：在你的 Agent `mcp_config.json` 中配置北大法宝 MCP（`pkulaw-search`），填入你自己的 Token（**切勿提交到公开仓库**）。
2. **免费零成本离线法典**：克隆开源项目 [tlgzs/china-law-search](https://github.com/tlgzs/china-law-search)（国家法律法规数据库离线 SQLite MCP）。
3. **手工补证**：从国家法律法规数据库（`flk.npc.gov.cn`）或最高法官网（`court.gov.cn`）复制逐字原文填入工作区 `verified_evidence_store.json`。

### 第四步：直接对话出题

- **法考大卷**：*“帮我按 2026 法考标准，用真实案例改编，出一套卷一（理论法＋刑法＋刑诉＋行政＋国公）或卷二（广义民商＋民诉仲裁＋国私国经）模拟卷，导出学生卷和教师卷。”*
- **本科期末**：*“帮我出一套法学本科《刑法学总论》或《民法学（物权与合同）》闭卷期末卷，90 分钟 100 分，带 IRAC 评分表与防重复扣分规则。”*

---

## 进阶：挂载本地个人资料（法考 PDF 或本科课程课件，均可选）

### 场景 A：挂载本地法考指导书与历年真题 PDF

如果你本地保存有个人学习用的 2026 指导用书或历年真题 PDF，可将其放在**本仓库之外的工作区**，运行一条命令建轻量 SQLite 索引（约 5 MB）：

```bash
pip install pypdf
python skills/cn-law-exam-author/scripts/build_local_index.py \
  --guides-dir /path/to/your/2026-guides \
  --past-exams-dir /path/to/your/past-exams \
  --out-db /path/to/workspace/index/civil_commercial_private.sqlite
```

### 场景 B：法学本科教师/学生挂载本校课程资料（无需任何法考 PDF！）

把任课教师的课程大纲、PPT 转 PDF 讲义、教材章节或往届本校期末试卷（支持 `.pdf` / `.docx` / `.md` / `.txt`）放进一个本地目录，运行：

```bash
python skills/cn-law-exam-author/scripts/build_local_index.py \
  --course-dir /path/to/your/course-materials \
  --course-name "民法学（合同编）" \
  --out-db /path/to/workspace/index/course_private.sqlite
```

检索时加上 `--course-only` 即可纯按本课程讲义与大纲范围出题（支持名词解释、概念辨析、法条评析、简答、案例、论述）：

```bash
python skills/cn-law-exam-author/scripts/query_corpus.py \
  --private-index /path/to/workspace/index/course_private.sqlite \
  --course-only --keyword "情势变更 违约责任"
```

---

## 运行自动化回归测试（45 项全科目与弱模型护栏门禁用例）

```bash
python skills/cn-law-exam-author/tests/run_regressions.py
```

## 开源与合规声明

- 本仓库代码与原创知识图谱采用 **MIT License** 开源。
- 严禁向公开仓库提交任何受版权保护的出版物扫描件、完整 OCR 文本、商业题库原件或个人 API Token（`.gitignore` 已默认拦截）。
- 本工具生成试题仅供学习练习与教学辅助，正式考试成卷前须经法学专业人员完成 L3 人工终审签字。
