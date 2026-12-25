# 零幻觉法源 100% 真实可靠核验协议（statutory-verification-protocol）

本 Skill 涉及的所有**法律、行政法规、司法解释**，必须满足 **100% 真实、原文逐字准确、效力状态最新**，严禁任何基于大模型记忆的“脑补条文”或“拼合改写”。

## 1. 权威法源白名单（仅认以下渠道）

1. **国家法律法规数据库**：`flk.npc.gov.cn`（法律、行政法规、司法解释官方权威文本）
2. **全国人大网 / 中国政府网**：`npc.gov.cn`、`gov.cn`
3. **最高人民法院 / 最高人民检察院官网**：`court.gov.cn`、`spp.gov.cn`
4. **国务院各部委官网**（部门规章/公告）：`*.gov.cn`（如 `moj.gov.cn`、`12348.gov.cn`）
5. **北大法宝 MCP 核验原文**（须返回完整历史/现行正文，仅返回沿革摘要不算通过）
6. **本地经人工签核的官方原件法典**（`official_local_corpus`，须注明具体文件名与版本）

## 2. 四条不可妥协的 L1 强拦截红线

1. **严禁 `model_memory` 入库**：每条证据必须记录 `verification_method`（仅允许 `official_web_fetch`、`pkulaw_mcp_fulltext`、`official_local_corpus`、`human_verified_original`）。只要是凭记忆默写，L1 脚本直接拦截。
2. **必须逐字原文（`verbatim_quote: true`）**：`text_excerpt` 必须是官方原文逐字摘录（可按款完整截取，严禁自行改写、拼合不同条文或夹带括号私货注释）。
3. **禁止泛主页敷衍链接**：`source_url` 必须指向该规范性文件的**具体详情页 URL**（例如 `https://www.court.gov.cn/fabu/xiangqing/282721.html`），严禁只填 `https://www.court.gov.cn/` 或 `https://flk.npc.gov.cn/` 等域名根目录。
4. **宁缺毋滥，查不到就停**：若网络/MCP 暂时无法核到某条法规的逐字原文、最新修订状态或历史版本，**立即中止该题放行**并在审校记录中标明「待权威库/人工补证」，严禁为了凑题数硬写。

## 3. 北大法宝 MCP（`pkulaw-search`）标准调用链（只考现行法，不建旧法库）

1. **查缓存**：先查工作区 `verified_evidence_store.json` 是否已有未过期的现行逐字核验记录；
2. **现行精确取条**：调用 `get_law_article(law_title, article_number)` 或 `get_law_articles_by_range(...)` 获取**现行有效版**逐字原文、版本号、发文字号、施行日与精确到条号的法宝链接（`?way=mcp#tiao_X`）；确认案情最早关键日期 `>= effective_date`；
3. **成题后法条幻觉终检**：将成题引用的法名、条号与原文送入 `verify_law_citations`，确认逐字一致、零错引条号；
4. **写入证据库并过 L1**：写入 `verified_evidence_store.json`（`verification_method: "pkulaw_mcp_fulltext"`、`verbatim_quote: true`、`status: "in_force"`），再由 `validate_exam.py` 执行 L1 自动校验。
