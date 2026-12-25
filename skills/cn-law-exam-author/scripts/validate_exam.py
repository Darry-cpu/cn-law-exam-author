#!/usr/bin/env python3
"""
L1 Deterministic Validator for cn-law-exam-author (v1.0.1, Python stdlib only).
Enforces:
  1. Schema, required fields & typo-field detection (weak-model safety)
  2. Dual-chain separation (no prep books / past exams / slides in evidence_refs)
  3. Material source_type <-> usage matching, verification, permissions & 2018+ official-exam ban
  4. Cross-year & preresearch guard
  5. Current-law-only & three-time-field validation (supports legal history & doctrine channels safely)
  6. Exact citation integrity (including 第X条之一/之二 sub-articles & excluding 合同第X条 false positives)
  7. Controversy Gate, viewpoint_showcase premise check & real-case adaptation honesty
  8. Blind-review cryptographic freshness (fact+answer hash) & independent solver_answer verification
  9. Weak-model quality guardrails (option length balance, absolute-word giveaways, bare article numbers in options)
 10. Two-layer anti-duplication (de-entity 3-gram Jaccard + element/variable fingerprint)
"""

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

SKILL_ROOT = Path(__file__).resolve().parent.parent

ALLOWED_VERIFICATION_METHODS = {
    "official_web_fetch",
    "pkulaw_mcp_fulltext",
    "official_local_corpus",
    "human_verified_original",
}

AUTHORITATIVE_DOMAIN_SUFFIXES = (
    ".gov.cn",
    "pkulaw.com",
    "pkulaw.cn",
    "un.org",
    "icj-cij.org",
    "wto.org",
    "wipo.int",
)

ALLOWED_MATERIAL_USAGES = {
    "syllabus": {"scope_lock"},
    "prep_core": {"knowledge_structure"},
    "prep_case_guide": {"case_design"},
    "official_past_exam": {"style_calibration"},
    "recalled_past_exam": {"style_calibration"},
    "institution_mock": {"style_calibration", "reference_only"},
    "original_mock": {"style_calibration", "reference_only"},
    "course_syllabus": {"course_scope_lock", "scope_lock"},
    "lecture_slides": {"instructor_emphasis", "knowledge_structure"},
    "textbook_chapter": {"knowledge_structure"},
    "past_course_exam": {"course_style_calibration", "style_calibration"},
    "unknown": set(),
}

SUBJECTIVE_TYPES = {
    "term_definition",
    "distinction",
    "statute_commentary",
    "short_answer",
    "case_analysis",
    "essay",
}

OBJECTIVE_TYPES = {"single_choice", "multi_choice", "indefinite_choice"}

BINDING_EVIDENCE_TYPES = {
    "statute",
    "judicial_interpretation",
    "administrative_regulation",
    "departmental_rule",
    "international_treaty",
    "official_policy_document",
    "authoritative_doctrine_source",
    "historical_legal_source",
    "spc_guiding_case",
}

COMMON_TYPO_FIELDS = {
    "reasoning_hops": "knowledge_hops",
    "hops": "knowledge_hops",
    "answers": "answer",
    "evidences": "evidence_refs",
    "materials": "material_refs",
    "option": "options",
    "dates": "situation_dates",
}

STEM_SPOILER_PATTERNS = [
    r"构成非善意",
    r"构成善意相对人",
    r"构成表见代理",
    r"构成无权代理",
    r"属于无效合同",
    r"该合同无效",
    r"应当承担连带责任",
    r"享有相互追偿权",
    r"不享有追偿权",
    r"构成(?:正当防卫|防卫过当|紧急避险|犯罪中止|犯罪未遂|盗窃罪|诈骗罪|抢劫罪|故意杀人罪|绑架罪|受贿罪|贪污罪)",
    r"属于非法证据应当排除",
    r"该行政行为无效",
    r"该仲裁协议无效",
]

GIVEAWAY_ABSOLUTE_RE = re.compile(r"一律|凡是|绝对|必须无条件|一概|毫无例外")
BARE_ART_IN_OPT_RE = re.compile(r"(?:依照|根据|违反|适用|按照|符合)第[零〇一二两三四五六七八九十百千\d]+条")
ART_REF_RE = re.compile(
    r"(?<!合同)(?<!协议)(?<!章程)(?<!约定)(?<!条款)(?<!清单)(?<!规则)(?<!上述)(?<!本)(?<!该)(?<!前)(?<!后)"
    r"第([零〇一二两三四五六七八九十百千\d]+)条(?:之([一二三四五六七八九十\d]+))?"
)
CN_DIGIT_MAP = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def normalize_law_title(title: str) -> str:
    t = re.sub(r"[（(][^（）()]{2,20}(?:修订|修正|通过|试行|发布)[^（）()]*[）)]", "", title)
    t = re.sub(r"[（(](?:19|20)\d{2}[）)]", "", t)
    t = t.replace("（", "(").replace("）", ")").replace("《", "").replace("》", "").replace("〈", "").replace("〉", "")
    return re.sub(r"\s+", "", t).strip()


def _compact_interp_title(nt: str) -> str:
    c = nt.replace("最高人民法院关于适用", "").replace("最高人民法院、最高人民检察院关于办理", "")
    return c.replace("中华人民共和国", "").replace("有关", "").replace("若干问题的", "").replace("的", "")


def load_syllabus_statute_titles() -> Tuple[Set[str], Set[str]]:
    kdir = SKILL_ROOT / "knowledge"
    if not kdir.exists():
        return set(), set()
    exact_titles: Set[str] = set()
    compact_titles: Set[str] = set()
    for syl_path in sorted(kdir.glob("*_syllabus_2026.json")):
        try:
            data = json.loads(syl_path.read_text(encoding="utf-8"))
            for s in data.get("subjects", []):
                for st in s.get("appendix_statutes", []):
                    nt = normalize_law_title(st.get("title", ""))
                    if nt:
                        exact_titles.add(nt)
                        compact_titles.add(_compact_interp_title(nt))
        except Exception:
            continue
    return exact_titles, compact_titles


def is_in_syllabus(title: str, exact_titles: Set[str], compact_titles: Set[str]) -> bool:
    nt = normalize_law_title(title)
    if not nt:
        return False
    if nt in exact_titles:
        return True
    if len(nt) >= 4 and any(st.endswith(nt) for st in exact_titles):
        return True
    ct = _compact_interp_title(nt)
    return len(ct) >= 5 and ct in compact_titles


def parse_date(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d")


def cn_or_arabic_to_int(token: str) -> int:
    token = token.strip()
    if token.isdigit():
        return int(token)
    total = 0
    num = 0
    unit_map = {"十": 10, "百": 100, "千": 1000}
    for ch in token:
        if ch in CN_DIGIT_MAP:
            num = CN_DIGIT_MAP[ch]
        elif ch in unit_map:
            u = unit_map[ch]
            if num == 0 and u == 10:
                num = 1
            total += num * u
            num = 0
    return total + num


def extract_article_key(text: str) -> Optional[str]:
    """Extract canonical article key preserving 之几 sub-articles, e.g. '287' or '287之2'."""
    m = re.search(r"第([零〇一二两三四五六七八九十百千\d]+)条(?:之([一二三四五六七八九十\d]+))?", text or "")
    if not m:
        return None
    main_no = cn_or_arabic_to_int(m.group(1))
    if main_no <= 0:
        return None
    if m.group(2):
        sub_no = cn_or_arabic_to_int(m.group(2))
        if sub_no > 0:
            return f"{main_no}之{sub_no}"
    return str(main_no)


def extract_article_number(text: str) -> int:
    k = extract_article_key(text)
    if not k:
        return -1
    return int(k.split("之")[0])


def compute_fact_hash(q: Dict[str, Any]) -> str:
    """Deterministic SHA-256 fingerprint of all key facts AND answer key affecting legal conclusions."""
    payload = {
        "stem": (q.get("stem") or "").strip(),
        "shared_stem": (q.get("shared_stem") or "").strip(),
        "sub_questions": q.get("sub_questions") or [],
        "options": [
            {"key": o.get("key"), "text": (o.get("text") or "").strip(), "is_correct": bool(o.get("is_correct"))}
            for o in (q.get("options") or [])
        ],
        "answer": sorted(q.get("answer") or []),
        "situation_dates": sorted(
            [{"event": x.get("event", ""), "date": x.get("date", "")} for x in (q.get("situation_dates") or [])],
            key=lambda item: (item["date"], item["event"]),
        ),
        "fact_variables": sorted(q.get("fact_variables") or []),
        "evidence_refs": sorted(q.get("evidence_refs") or []),
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def check_formal_readiness(questions: List[Dict[str, Any]]) -> List[str]:
    """Single source of truth for L2 blind-review completeness, answer consistency & hash freshness."""
    blockers: List[str] = []
    for q in questions:
        qid = q.get("id", "<unknown>")
        rstat = q.get("review_status")
        br = q.get("blind_review") or {}
        if rstat not in {"l2_blind_passed", "l3_human_approved"}:
            blockers.append(f"[{qid}] 未完成遮答案独立盲审复核（当前状态={rstat}），仅可导出试制稿（--release-mode trial）")
            continue
        if br.get("matched") is not True:
            blockers.append(f"[{qid}] 独立盲审未通过（matched={br.get('matched')}），禁止正式出卷")
            continue
        if q.get("question_type") in OBJECTIVE_TYPES:
            s_ans = br.get("solver_answer")
            if isinstance(s_ans, str):
                s_ans = [s_ans]
            if sorted(s_ans or []) != sorted(q.get("answer") or []):
                blockers.append(
                    f"[{qid}] 盲审答案与标准答案不一致（solver_answer={s_ans} != answer={q.get('answer')}），禁止正式出卷"
                )
                continue
        if br.get("is_unique_answer") is False:
            blockers.append(f"[{qid}] 盲审判定存在双解或无解风险（is_unique_answer=false），须修订后重审")
            continue
        if br.get("missing_facts"):
            blockers.append(f"[{qid}] 盲审发现关键事实缺口（missing_facts={br.get('missing_facts')}），须补全后重审")
            continue
        if q.get("mode") == "bar_exam_mock" and q.get("difficulty") in {"medium", "hard"} and br.get("is_trivial_statute_recital") is True:
            blockers.append(f"[{qid}] 盲审判定为直白法条复述题（is_trivial_statute_recital=true），不得以 {q.get('difficulty')} 正式出卷")
            continue
        cur_hash = compute_fact_hash(q)
        if br.get("reviewed_fact_hash") != cur_hash:
            blockers.append(
                f"[{qid}] 改了关键事实或答案却没重审（当前指纹={cur_hash} != 盲审指纹={br.get('reviewed_fact_hash')}），禁止正式出卷"
            )
    return blockers


def normalize_deentity(text: str) -> str:
    t = re.sub(r"\d{4}年\d{1,2}月\d{1,2}日|\d{4}-\d{2}-\d{2}", "DATE", text)
    t = re.sub(r"\d+(?:\.\d+)?(?:万元|元|万|亿|%|个月|年|日|天)", "AMT", t)
    t = re.sub(r"[甲乙丙丁戊己庚辛壬癸](?:公司|银行|某|企业|集团)?", "P", t)
    t = re.sub(r"[A-Z](?:公司|银行|市|区|县|厂)", "P", t)
    t = re.sub(r"[张王李赵刘陈杨黄周吴徐孙胡朱高林何郭马罗]某", "P", t)
    return re.sub(r"[\s，。、；：！？“”‘’（）()《》\-—·]", "", t)


def ngrams(text: str, n: int = 3) -> Set[str]:
    if len(text) < n:
        return {text} if text else set()
    return {text[i : i + n] for i in range(len(text) - n + 1)}


def jaccard(a: Set[str], b: Set[str]) -> float:
    if not a and not b:
        return 0.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def validate_batch(
    questions: List[Dict[str, Any]],
    materials: List[Dict[str, Any]],
    evidence: List[Dict[str, Any]],
    blueprint: Optional[Dict[str, Any]] = None,
    strict_similarity: float = 0.65,
    strict_syllabus: bool = False,
    strict_quality: bool = False,
) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    mat_map = {m["material_id"]: m for m in materials}
    ev_map = {e["evidence_id"]: e for e in evidence}
    syl_exact, syl_compact = load_syllabus_statute_titles()
    bar_obj_difficulties: List[str] = []

    for m in materials:
        mid = m.get("material_id", "<unknown>")
        if m.get("source_type") == "official_past_exam" and m.get("material_year", 0) >= 2018:
            errors.append(
                f"[MATERIAL:{mid}] 2018年及以后法考未公开官方真题，不得标为 official_past_exam（回忆题冒充官方题） -> 修复：改标 recalled_past_exam"
            )

    for e in evidence:
        eid = e.get("evidence_id", "<unknown>")
        etype = e.get("evidence_type")
        if etype == "spc_reference_case" and e.get("case_usage") == "analogous_binding":
            errors.append(f"[EVIDENCE:{eid}] 人民法院案例库参考案例不得升格为指导性案例（case_usage 不能为 analogous_binding）")
        vmethod = e.get("verification_method")
        if vmethod not in ALLOWED_VERIFICATION_METHODS:
            errors.append(
                f"[EVIDENCE:{eid}] 法源核验方式不合规（{vmethod}）：严禁凭模型记忆入库 -> 修复：改经 pkulaw-search/官方站核验并设为 {sorted(ALLOWED_VERIFICATION_METHODS)}"
            )
        if e.get("verbatim_quote") is not True:
            errors.append(f"[EVIDENCE:{eid}] 法源摘录必须为官方逐字原文（verbatim_quote 必须为 true）")
        if not (e.get("text_excerpt") or "").strip() or not (e.get("article_ref") or "").strip():
            errors.append(f"[EVIDENCE:{eid}] 引文缺失：缺少 article_ref 或 text_excerpt 原文")
        else:
            ref_key = extract_article_key(e.get("article_ref", ""))
            head_key = extract_article_key(e.get("text_excerpt", "")[:80])
            if ref_key and head_key and ref_key != head_key:
                errors.append(
                    f"[EVIDENCE:{eid}] 引文写错：article_ref（{e.get('article_ref')} -> 第{ref_key}条）与原文开头条号（第{head_key}条）不一致"
                )
        surl = (e.get("source_url") or "").strip()
        if vmethod != "official_local_corpus" and etype not in {"authoritative_doctrine_source", "historical_legal_source"}:
            parsed = urlparse(surl)
            host = (parsed.hostname or "").lower()
            path_clean = (parsed.path or "").strip("/")
            if not host or not any(host.endswith(suf) or host == suf.lstrip(".") for suf in AUTHORITATIVE_DOMAIN_SUFFIXES):
                errors.append(f"[EVIDENCE:{eid}] source_url 域名不在权威法源白名单内: {surl}")
            elif not path_clean and not parsed.query:
                errors.append(f"[EVIDENCE:{eid}] source_url 禁止仅填官网首页根目录，必须指向具体法规详情页: {surl}")

    seen_ids: Set[str] = set()
    norm_grams: List[Tuple[str, Set[str]]] = []
    fingerprints: Dict[Tuple[str, Tuple[str, ...], Tuple[str, ...]], str] = {}

    for idx, q in enumerate(questions):
        qid = q.get("id", f"ITEM_{idx+1}")
        if qid in seen_ids:
            errors.append(f"[{qid}] 题目 id 重复")
        seen_ids.add(qid)

        # Typo-field guardrail (weak-model safety)
        for bad_k, good_k in COMMON_TYPO_FIELDS.items():
            if bad_k in q:
                errors.append(f"[{qid}] 字段名拼写错误 '{bad_k}' -> 修复：请改为 '{good_k}'")

        req = [
            "id", "mode", "question_type", "topic_id", "points",
            "legal_elements", "fact_variables", "situation_dates",
            "knowledge_cutoff", "controversy_status", "material_refs",
            "evidence_refs", "stem", "answer", "reasoning", "review_status",
        ]
        missing = [k for k in req if k not in q or q[k] is None]
        if missing:
            errors.append(f"[{qid}] 缺少必填字段: {missing} -> 修复：可用 scripts/exam_kit.py scaffold 参考标准模板")
            continue

        mode = q["mode"]
        qtype = q["question_type"]
        topic_id = str(q.get("topic_id") or "")
        is_legal_history = topic_id.startswith("theory.history.")

        # 2. Controversy Gate & Viewpoint Showcase Guard
        if mode == "bar_exam_mock" and qtype in OBJECTIVE_TYPES and q["controversy_status"] == "active_controversy":
            errors.append(f"[{qid}] 争议点拦截：无定调激烈学说争议（active_controversy）严禁进入法考客观题")
        if q["controversy_status"] == "viewpoint_showcase":
            if not (q.get("viewpoint_alignment") or "").strip():
                errors.append(f"[{qid}] 观点展示题缺少 viewpoint_alignment 立场说明")
            if qtype in OBJECTIVE_TYPES:
                if not any(k in q.get("stem", "") for k in ["按照", "根据", "观点", "学说", "理论", "立场"]):
                    errors.append(f"[{qid}] 观点展示客观题必须在题干中显式给定立场前提或观点对比问法")

        # 2b. Real-Case Adaptation integrity check
        ca = q.get("case_adaptation")
        if ca and ca.get("adaptation_mode") == "real_case_adapted":
            if not (ca.get("real_case_source") or "").strip():
                errors.append(f"[{qid}] 宣称改编自真实案例（real_case_adapted）但缺少可核验的 real_case_source 出处")
            if not (ca.get("adaptation_notes") or "").strip():
                errors.append(f"[{qid}] 宣称改编自真实案例（real_case_adapted）但缺少 adaptation_notes 改编与复核说明")

        # 2c. Difficulty & knowledge_hops consistency check (no None bypass!)
        diff = q.get("difficulty")
        hops = q.get("knowledge_hops")
        if diff == "hard":
            if hops is None or hops < 2 or len(q.get("legal_elements", [])) < 2:
                errors.append(
                    f"[{qid}] 难度标定不实：标记为 hard 的题目须显式填写 knowledge_hops >= 2 且至少 2 个 legal_elements"
                )
        elif diff == "medium" and hops is not None and hops < 2 and mode == "bar_exam_mock":
            warnings.append(f"[{qid}] 法考 medium 题建议至少 2 跳推理（当前 knowledge_hops={hops}）")
        if mode == "bar_exam_mock" and qtype in OBJECTIVE_TYPES and diff:
            bar_obj_difficulties.append(diff)

        # 3. Material refs validation
        for mref in q.get("material_refs", []):
            mid = mref.get("material_id")
            usage = mref.get("usage")
            if mid not in mat_map:
                errors.append(f"[{qid}] material_refs 引用了未建档的材料 ID: {mid}")
                continue
            mat = mat_map[mid]
            stype = mat.get("source_type")
            if stype not in ALLOWED_MATERIAL_USAGES or usage not in ALLOWED_MATERIAL_USAGES[stype]:
                errors.append(f"[{qid}] 素材类型与用途不匹配或禁止入库: {mid} (source_type={stype}, usage={usage})")
            if mat.get("verification_status") == "unverified":
                errors.append(f"[{qid}] 书目/出处未核验（unverified）的材料不得进入生成引用: {mid}")
            perms = mat.get("permissions", {})
            if not perms.get("allow_tagging", False) or not perms.get("allow_citation", False):
                errors.append(f"[{qid}] 权限不允许标注或引用的材料不得进入生成引用: {mid}")

            target_year = q.get("target_year")
            mat_year = mat.get("material_year")
            if (
                mode == "bar_exam_mock"
                and target_year
                and mat_year
                and stype in {"syllabus", "prep_core", "prep_case_guide"}
                and target_year > mat_year
            ):
                if not q.get("is_preresearch", False) or q.get("baseline_year") != mat_year:
                    errors.append(
                        f"[{qid}] 跨年度拦截：目标年 {target_year} 引用了 {mat_year} 年大纲/辅导书（{mid}），"
                        f"必须显式标注 is_preresearch=true 且 baseline_year={mat_year}"
                    )

        # 4. Evidence refs validation (dual-chain separation + current-law-only)
        ev_refs = q.get("evidence_refs", [])
        if not ev_refs:
            errors.append(f"[{qid}] 缺少 evidence_refs，缺法源证据的题严禁放行")
            continue

        has_binding_source = False
        resolved_evs = []
        for eid in ev_refs:
            if eid in mat_map:
                errors.append(f"[{qid}] 双链污染：素材/辅导书 ID ({eid}) 严禁填入 evidence_refs")
                continue
            if eid not in ev_map:
                errors.append(f"[{qid}] evidence_refs 引用了未核验入库的证据 ID: {eid}")
                continue
            ev = ev_map[eid]
            if ev.get("evidence_type") == "historical_legal_source" and not is_legal_history:
                errors.append(
                    f"[{qid}] 只考现行法拦截：historical_legal_source（{eid}）仅限中国法律史(theory.history.*)使用，正法科目不得引入旧法/历史法典"
                )
                continue
            resolved_evs.append(ev)
            if ev.get("evidence_type") in BINDING_EVIDENCE_TYPES:
                has_binding_source = True

        if not has_binding_source:
            errors.append(f"[{qid}] 证据层级不足：evidence_refs 必须包含至少一条有效法源/权威依据")

        # 4a. Citation accuracy in reasoning & option rationales (supports 第X条之Y, ignores 合同第X条)
        ev_art_keys = {extract_article_key(ev.get("article_ref", "")) for ev in resolved_evs}
        ev_art_keys.discard(None)
        if ev_art_keys:
            cited_text = (q.get("reasoning") or "") + " " + " ".join(o.get("rationale", "") for o in (q.get("options") or []))
            cited_keys: Set[str] = set()
            for m in ART_REF_RE.finditer(cited_text):
                main_no = cn_or_arabic_to_int(m.group(1))
                if main_no <= 0:
                    continue
                if m.group(2):
                    sub_no = cn_or_arabic_to_int(m.group(2))
                    cited_keys.add(f"{main_no}之{sub_no}" if sub_no > 0 else str(main_no))
                else:
                    cited_keys.add(str(main_no))
            unverified_cited = sorted(k for k in cited_keys if k not in ev_art_keys)
            if unverified_cited:
                errors.append(
                    f"[{qid}] 引文写错或漏核：解析中引用了未在 evidence_refs 核验入库的条号 {['第'+k+'条' for k in unverified_cited]}（已核条号: {sorted(ev_art_keys)}）"
                )

        # 4b. Syllabus appendix scope check (tightened exact/core matching across ALL 18 subjects)
        if mode == "bar_exam_mock" and syl_exact:
            for ev in resolved_evs:
                if ev.get("status") == "in_force" and ev.get("evidence_type") in {"statute", "judicial_interpretation", "administrative_regulation"}:
                    if not is_in_syllabus(ev.get("title", ""), syl_exact, syl_compact):
                        msg = f"[{qid}] 法规范围核查：{ev['title']} 未匹配2026年法考官方大纲（全18科）附录法规目录，请确认是否超纲"
                        if strict_syllabus:
                            errors.append(msg)
                        else:
                            warnings.append(msg)

        # 5. Three-time-field & current-law-only validation
        kc = q["knowledge_cutoff"]
        kc_dt = None
        if kc != "TBD_CONFIRM":
            try:
                kc_dt = parse_date(kc)
            except ValueError:
                errors.append(f"[{qid}] knowledge_cutoff 格式非法（须 YYYY-MM-DD 或 TBD_CONFIRM）: {kc}")

        raw_sits = q.get("situation_dates") or []
        if not raw_sits:
            errors.append(f"[{qid}] 关键日期缺失：situation_dates 不能为空")
        sit_dates: List[Tuple[str, datetime]] = []
        for sd in raw_sits:
            dstr = (sd.get("date") or "").strip()
            if not dstr:
                errors.append(f"[{qid}] 关键日期缺失：事件 '{sd.get('event')}' 缺少 date")
                continue
            if is_legal_history and (dstr == "HISTORICAL" or re.match(r"^(?:公元前)?\d{1,4}年", dstr)):
                continue
            try:
                sit_dates.append((sd["event"], parse_date(dstr)))
            except Exception:
                errors.append(f"[{qid}] situation_dates 日期非法（须 YYYY-MM-DD）: {sd}")

        if sit_dates and kc_dt:
            max_sit = max(d for _, d in sit_dates)
            if max_sit > kc_dt:
                warnings.append(
                    f"[{qid}] 案情最晚日期 ({max_sit.strftime('%Y-%m-%d')}) 晚于知识截止日 ({kc})，请确认是否故意设置未来时间"
                )

        if resolved_evs:
            min_sit = min(d for _, d in sit_dates) if sit_dates else None
            for ev in resolved_evs:
                eid = ev["evidence_id"]
                etype = ev.get("evidence_type")
                if etype == "historical_legal_source" and is_legal_history:
                    continue
                if ev.get("status") == "not_yet_effective":
                    errors.append(f"[{qid}] 禁止提前适用尚未生效的条文: {eid}")
                if ev.get("status") in {"repealed", "amended"} or ev.get("expiry_or_replaced_date"):
                    errors.append(
                        f"[{qid}] 只考现行法拦截：证据 {eid} 状态为 {ev.get('status')}（或已废止/替代），本 Skill 只考现行有效法、不建旧法库"
                    )
                if etype == "authoritative_doctrine_source" and (ev.get("effective_date") or "").upper() == "N/A":
                    continue
                try:
                    eff_dt = parse_date(ev["effective_date"])
                except Exception:
                    errors.append(f"[{qid}] 证据 {eid} effective_date 格式非法")
                    continue
                if kc_dt and eff_dt > kc_dt:
                    errors.append(f"[{qid}] 证据 {eid} 施行日 ({ev['effective_date']}) 晚于知识截止日 ({kc})")
                if min_sit is not None and min_sit < eff_dt:
                    errors.append(
                        f"[{qid}] 关键日期早于施行日拦截：案情最早关键日期 ({min_sit.strftime('%Y-%m-%d')}) 早于现行法证据 {eid} 施行日 ({ev['effective_date']})"
                    )

        # 5b. Blind-review cryptographic freshness & independent answer verification (single non-duplicate path)
        br = q.get("blind_review")
        rstat = q.get("review_status")
        cur_fact_hash = compute_fact_hash(q)
        if br:
            dr = br.get("difficulty_rating")
            if dr is not None:
                valid_dr = (isinstance(dr, int) and not isinstance(dr, bool) and 1 <= dr <= 5) or (dr in {"easy", "medium", "hard"})
                if not valid_dr:
                    errors.append(f"[{qid}] blind_review.difficulty_rating 非法 ({dr})，须为 1-5 整数或 easy|medium|hard")
        if rstat in {"l2_blind_passed", "l3_human_approved"}:
            errors.extend(check_formal_readiness([q]))
        elif br:
            rev_hash = br.get("reviewed_fact_hash")
            if not rev_hash:
                errors.append(f"[{qid}] 盲审记录缺少 reviewed_fact_hash -> 修复：用 scripts/exam_kit.py stamp 写入盲审指纹")
            elif rev_hash != cur_fact_hash:
                errors.append(
                    f"[{qid}] 改了关键事实或答案却没重审拦截：当前指纹 ({cur_fact_hash}) != 盲审指纹 ({rev_hash})，须重新执行遮答案独立盲审"
                )

        # 6. Question-type specific validation + Weak-model objective quality guardrails
        if qtype in OBJECTIVE_TYPES:
            opts = q.get("options", [])
            if len(opts) != 4:
                errors.append(f"[{qid}] 客观题必须包含 4 个选项，当前为 {len(opts)}")
            else:
                keys = [o.get("key") for o in opts]
                if keys != ["A", "B", "C", "D"]:
                    errors.append(f"[{qid}] 选项键必须依次为 A,B,C,D，当前为 {keys}")
                correct_keys = [o["key"] for o in opts if o.get("is_correct")]
                if qtype == "single_choice" and len(correct_keys) != 1:
                    errors.append(f"[{qid}] 单选题必须恰好 1 个正确项，当前为 {len(correct_keys)} 个 ({correct_keys})")
                elif qtype == "multi_choice" and not (2 <= len(correct_keys) <= 4):
                    errors.append(f"[{qid}] 多选题必须有 2–4 个正确项，当前为 {len(correct_keys)} 个 ({correct_keys})")
                elif qtype == "indefinite_choice" and not (1 <= len(correct_keys) <= 4):
                    errors.append(f"[{qid}] 不定项选择题必须有 1–4 个正确项，当前为 {len(correct_keys)} 个 ({correct_keys})")
                if sorted(correct_keys) != sorted(q["answer"]):
                    errors.append(f"[{qid}] answer ({q['answer']}) 与 options.is_correct ({correct_keys}) 不一致")
                for o in opts:
                    if not (o.get("rationale") or "").strip():
                        errors.append(f"[{qid}] 选项 {o.get('key')} 缺少逐项解析 rationale")

                # Weak-model quality guardrail A: bare article number inside option text
                if mode == "bar_exam_mock":
                    bare_opts = [o["key"] for o in opts if BARE_ART_IN_OPT_RE.search(o.get("text") or "")]
                    if bare_opts:
                        msg = f"[{qid}] 选项 {bare_opts} 出现裸法条序号 -> 修复：改为具体法律后果或罪名，避免演变为死背条号题"
                        (errors if strict_quality else warnings).append(msg)

                # Weak-model quality guardrail B & C (single_choice): option length giveaway & all-distractor absolute words
                if qtype == "single_choice" and len(correct_keys) == 1:
                    c_opt = next(o for o in opts if o.get("is_correct"))
                    w_opts = [o for o in opts if not o.get("is_correct")]
                    c_len = len((c_opt.get("text") or "").strip())
                    w_lens = [len((o.get("text") or "").strip()) for o in w_opts]
                    avg_w = sum(w_lens) / len(w_lens) if w_lens else 0
                    if avg_w > 0 and c_len > avg_w * 1.55 and (c_len - max(w_lens)) >= 18:
                        lens_str = ", ".join(f"{o['key']}={len((o.get('text') or '').strip())}{'[正]' if o.get('is_correct') else ''}" for o in opts)
                        msg = f"[{qid}] 选项长度泄密风险（{lens_str}）：正确项明显过长 -> 修复：精简正确项或充实干扰项使字数均衡"
                        (errors if strict_quality else warnings).append(msg)
                    if all(GIVEAWAY_ABSOLUTE_RE.search(o.get("text") or "") for o in w_opts) and not GIVEAWAY_ABSOLUTE_RE.search(c_opt.get("text") or ""):
                        msg = f"[{qid}] 全部 3 个干扰项均含明显绝对词（一律/凡是/绝对等）-> 修复：改用易混要件或法定例外替换绝对词"
                        (errors if strict_quality else warnings).append(msg)

        elif qtype in SUBJECTIVE_TYPES:
            rubric = q.get("rubric")
            if not rubric:
                errors.append(f"[{qid}] 主观题缺少评分表 rubric")
            else:
                for rk in ["framework", "book_policy", "no_double_penalty_rule", "criteria"]:
                    if not rubric.get(rk):
                        errors.append(f"[{qid}] rubric 缺少字段: {rk}")
                crit = rubric.get("criteria", [])
                total_rubric_pts = sum(float(c.get("max_points", 0)) for c in crit)
                if abs(total_rubric_pts - float(q["points"])) > 1e-6:
                    errors.append(f"[{qid}] rubric 给分项总分 ({total_rubric_pts}) 与题目分值 ({q['points']}) 不一致")

        # 7. Stem spoiler check
        stem = q.get("stem", "")
        for pat in STEM_SPOILER_PATTERNS:
            if re.search(pat, stem):
                errors.append(f"[{qid}] 题干违反“事实与法律评价分离”红线，命中剧透表述: {pat}")

        # 8. Two-layer anti-duplication
        norm_text = normalize_deentity(stem + " " + " ".join(o.get("text", "") for o in q.get("options", [])))
        cur_grams = ngrams(norm_text, 3)
        for prev_id, prev_grams in norm_grams:
            sim = jaccard(cur_grams, prev_grams)
            if sim >= strict_similarity:
                errors.append(f"[{qid}] 去实体化查重未通过：与 {prev_id} 的相似度为 {sim:.2f} (>= {strict_similarity})，疑似换皮题")
        norm_grams.append((qid, cur_grams))

        fp = (mode, tuple(sorted(q["legal_elements"])), tuple(sorted(q["fact_variables"])))
        if fp in fingerprints:
            errors.append(f"[{qid}] 要件组合指纹重复：与 {fingerprints[fp]} 的 legal_elements 与 fact_variables 完全重合")
        else:
            fingerprints[fp] = qid

    if len(bar_obj_difficulties) >= 10:
        easy_ratio = bar_obj_difficulties.count("easy") / len(bar_obj_difficulties)
        if easy_ratio > 0.35:
            warnings.append(f"[DIFFICULTY_MIX] 法考客观题 easy 占比过高 ({easy_ratio:.0%} > 35%)，建议控制在 20% 以内")

    if blueprint:
        bp_total = float(blueprint.get("exam_conditions", {}).get("total_points", 0))
        q_total = sum(float(q.get("points", 0)) for q in questions)
        if bp_total and abs(bp_total - q_total) > 1e-6:
            warnings.append(f"[BLUEPRINT] 题目总分 ({q_total}) 与蓝图总分 ({bp_total}) 不同")

    return errors, warnings


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="L1 Deterministic Exam Validator (v1.0.1)")
    parser.add_argument("--questions", required=True)
    parser.add_argument("--materials", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--blueprint", required=False)
    parser.add_argument("--similarity", type=float, default=0.65)
    parser.add_argument("--strict-syllabus", action="store_true", help="Upgrade out-of-syllabus statute warnings to hard errors")
    parser.add_argument("--strict-quality", action="store_true", help="Upgrade weak-model option quality warnings to hard errors")
    args = parser.parse_args()

    questions = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    materials = json.loads(Path(args.materials).read_text(encoding="utf-8"))
    evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
    blueprint = json.loads(Path(args.blueprint).read_text(encoding="utf-8")) if args.blueprint else None

    if isinstance(questions, dict) and "questions" in questions:
        questions = questions["questions"]
    if isinstance(materials, dict) and "materials" in materials:
        materials = materials["materials"]
    if isinstance(evidence, dict) and "evidence" in evidence:
        evidence = evidence["evidence"]

    errors, warnings = validate_batch(
        questions, materials, evidence, blueprint, args.similarity, args.strict_syllabus, args.strict_quality
    )

    for w in warnings:
        print("WARNING:", w)
    if errors:
        print(f"FAIL: {len(errors)} error(s) found:")
        for e in errors:
            print("  ERROR:", e)
        return 1

    print(f"PASS: {len(questions)} question(s) validated with 0 errors ({len(warnings)} warning(s)).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
