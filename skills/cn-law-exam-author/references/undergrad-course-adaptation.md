# 法学本科课程测试题个性化适配规范（undergrad-course-adaptation）

本规范专用于 `undergrad_final`（法学本科期末考试、期中随堂测验与课程题库建设），确保本科命题**绝不照搬法考套路**，而是深度贴合具体高校、任课教师课件与课程教学大纲。

## 1. 本科专属个性化建库（支持 PDF / DOCX / MD / TXT）

教师或学生无需拥有任何法考指导书，只需把自己的课程资料放入本地工作区目录（Skill 仓库之外）：
- `course_syllabus`（课程教学大纲与考核大纲）→ 用途 `course_scope_lock`
- `lecture_slides`（任课教师 PPT 转 PDF / 课堂讲义 / 笔记）→ 用途 `instructor_emphasis`
- `textbook_chapter`（指定本科教材章节，如马工程教材或名家教科书）→ 用途 `knowledge_structure`
- `past_course_exam`（往届本校本科期末真题/样卷）→ 用途 `course_style_calibration`

一键构建课程专属私有索引：
```powershell
python "<skill_dir>/scripts/build_local_index.py" --course-dir "<workspace>/course-materials" --course-name "民法学（合同编）" --out-db "<workspace>/index/course_private.sqlite"
```
建库后，`query_corpus.py --private-index "<workspace>/index/course_private.sqlite" --keyword "<考点>"` 会优先召回该课程的讲义重点、章节边界和往届校考风格。

> **双链红线不变**：教师课件与教材只能入 `material_refs`，用来锁范围、对齐学派重点；涉及现行法规则结论时，仍须经法源核验入 `evidence_refs`（纯法理/学说名词解释与概念辨析题须以对应基本法核心条文或权威法源为锚点）。

## 2. 本科高频全题型命题与评分要点

除单选、多选、简答、案例分析、论述外，本 Skill 完整支持以下 3 类法学本科期末核心题型：

| 题型 | `question_type` | 命题规范 | 闭卷评分要点（`rubric`） |
| --- | --- | --- | --- |
| **名词解释** | `term_definition` | 选取课程核心基础概念（如“占有改定”“表见代理”“横向法人人格否认”），每题 3–5 分。 | 按「上位属概念＋核心构成特征＋法律效果/制度意义」三层拆给分点，闭卷不强求背法条号。 |
| **概念辨析题** | `distinction` | 选取成对易混概念（如“一般保证与连带责任保证”“债务加入与保证”“决议不成立与决议可撤销”），每题 6–10 分。 | 按「共同点/前提（1–2 分）＋ 3–4 项核心区分维度（构成要件/行使方式/法律后果）＋简例」给分。 |
| **法条评析题** | `statute_commentary` | 给出 1 条核心法条原文（经法源核验 100% 逐字准确），要求评析其立法目的、构成要件、体系位置或实务适用争议，每题 10–15 分。 | 设问分层明确；允许并鼓励在评分表中写明“任课教师课堂强调的学派立场＋其他言之成理的替代论证均给满分”。 |

## 3. 本科期末与法考命题的 4 项硬区分

1. **范围铁律**：严禁超出 `course_chapters` 讲授范围，不得把法考常考但本课程未讲授的偏门司法解释塞进本科期末卷。
2. **闭卷友好**：`book_policy == "closed_book"` 时，评分表明确“不要求背诵精确法条号，答出规范核心要件与法律效果即给满分依据分”。
3. **学说开放性**：本科主观题鼓励设置适度学说争议（如物权行为无因性、混合共同担保追偿肯定说 vs 否定说），并在 `blueprint.instructor_stance_notes` 中记录任课教师倾向，同时保证替代论证得分空间。
4. **防重复扣分**：案例题多问之间若存在逻辑推导关联，必须在 `rubric.no_double_penalty_rule` 写清前置错误不连坐扣零分规则。
