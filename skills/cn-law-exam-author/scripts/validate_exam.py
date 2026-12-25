#!/usr/bin/env python3
"""
L1 Deterministic Validator for cn-law-exam-author.
Zero external dependencies (Python stdlib only).
Checks:
  1. Schema & required fields
  2. Dual-chain separation (no prep books / past exams in evidence_refs)
  3. Material source_type <-> usage matching, verification & permissions, 2018+ official exam ban
  4. Cross-year & preresearch guard
  5. Three-time-field temporal validity (no premature rules, cross-effective-date transitional rule required)
  6. Controversy Gate (no active_controversy in bar_exam_mock single_choice)
  7. Case hierarchy check
  8. Option/answer uniqueness & rubric point sum
  9. Stem legal-conclusion spoiler check
 10. Two-layer anti-duplication (de-entity 3-gram Jaccard + element/variable fingerprint)
"""

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple
from urllib.parse import urlparse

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
    "unknown": set(),  # Forbidden from generation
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


def normalize_law_title(title: str) -> str:
    t = re.sub(r"[（(][^（）()]{2,20}(?:修订|修正|通过|试行|发布)[^（）()]*[）)]", "", title)
    t = t.replace("（", "(").replace("）", ")").replace("《", "").replace("》", "").replace("〈", "").replace("〉", "")
    return re.sub(r"\s+", "", t).strip()


def load_syllabus_statute_titles() -> Set[str]:
    kdir = Path(__file__).resolve().parent.parent / "knowledge"
    if not kdir.exists():
        return set()
    titles: Set[str] = set()
    for syl_path in sorted(kdir.glob("*_syllabus_2026.json")):
        try:
            data = json.loads(syl_path.read_text(encoding="utf-8"))
            for s in data.get("subjects", []):
                for st in s.get("appendix_statutes", []):
                    t = normalize_law_title(st.get("title", ""))
                    if t:
                        titles.add(t)
        except Exception:
            continue
    return titles

BINDING_EVIDENCE_TYPES = {
    "statute",
    "judicial_interpretation",
    "administrative_regulation",
    "departmental_rule",
    "international_treaty",
    "official_policy_document",
    "spc_guiding_case",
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


def parse_date(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d")


CN_DIGIT_MAP = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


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


def extract_article_number(text: str) -> int:
    m = re.search(r"第([零〇一二两三四五六七八九十百千\d]+)条", text or "")
    if not m:
        return -1
    return cn_or_arabic_to_int(m.group(1))


def compute_fact_hash(q: Dict[str, Any]) -> str:
    """Deterministic SHA-256 fingerprint of all key facts affecting legal conclusions."""
    payload = {
        "stem": (q.get("stem") or "").strip(),
        "shared_stem": (q.get("shared_stem") or "").strip(),
        "sub_questions": q.get("sub_questions") or [],
        "options": [{"key": o.get("key"), "text": (o.get("text") or "").strip()} for o in (q.get("options") or [])],
        "situation_dates": sorted(
            [{"event": x.get("event", ""), "date": x.get("date", "")} for x in (q.get("situation_dates") or [])],
            key=lambda item: (item["date"], item["event"]),
        ),
        "fact_variables": sorted(q.get("fact_variables") or []),
        "evidence_refs": sorted(q.get("evidence_refs") or []),
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def normalize_deentity(text: str) -> str:
    """Strip party names, company names, amounts, dates for anti-skin-swap dedup."""
    t = text
    t = re.sub(r"\d{4}年\d{1,2}月\d{1,2}日|\d{4}-\d{2}-\d{2}", "DATE", t)
    t = re.sub(r"\d+(?:\.\d+)?(?:万元|元|万|亿|%|个月|年|日|天)", "AMT", t)
    t = re.sub(r"[甲乙丙丁戊己庚辛壬癸](?:公司|银行|某|企业|集团)?", "P", t)
    t = re.sub(r"[A-Z](?:公司|银行|市|区|县|厂)", "P", t)
    t = re.sub(r"[张王李赵刘陈杨黄周吴徐孙胡朱高林何郭马罗]某", "P", t)
    t = re.sub(r"[\s，。、；：！？“”‘’（）()《》\-—·]", "", t)
    return t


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
    blueprint: Dict[str, Any] = None,
    strict_similarity: float = 0.65,
    strict_syllabus: bool = False,
) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    mat_map = {m["material_id"]: m for m in materials}
    ev_map = {e["evidence_id"]: e for e in evidence}
    syllabus_statutes = load_syllabus_statute_titles()
    bar_obj_difficulties: List[str] = []

    # Check materials themselves for 2018+ official past exam mislabeling
    for m in materials:
        mid = m.get("material_id", "<unknown>")
        if m.get("source_type") == "official_past_exam" and m.get("material_year", 0) >= 2018:
            errors.append(
                f"[MATERIAL:{mid}] 2018年及以后法考未公开官方真题，不得标为 official_past_exam（回忆题冒充官方题）"
            )

    # Check evidence records themselves for case hierarchy & 100% reliable statutory verification
    for e in evidence:
        eid = e.get("evidence_id", "<unknown>")
        if e.get("evidence_type") == "spc_reference_case" and e.get("case_usage") == "analogous_binding":
            errors.append(
                f"[EVIDENCE:{eid}] 人民法院案例库参考案例不得升格为指导性案例（case_usage 不能为 analogous_binding）"
            )
        vmethod = e.get("verification_method")
        if vmethod not in ALLOWED_VERIFICATION_METHODS:
            errors.append(
                f"[EVIDENCE:{eid}] 法源核验方式不合规（{vmethod}）：严禁凭模型记忆入库，须为 {sorted(ALLOWED_VERIFICATION_METHODS)}"
            )
        if e.get("verbatim_quote") is not True:
            errors.append(
                f"[EVIDENCE:{eid}] 法源摘录必须为官方逐字原文（verbatim_quote 必须为 true，严禁改写或拼合条文）"
            )
        if not (e.get("text_excerpt") or "").strip() or not (e.get("article_ref") or "").strip():
            errors.append(f"[EVIDENCE:{eid}] 引文缺失：缺少 article_ref 或 text_excerpt 原文")
        else:
            ref_no = extract_article_number(e.get("article_ref", ""))
            head_no = extract_article_number(e.get("text_excerpt", "")[:32])
            if ref_no > 0 and head_no > 0 and ref_no != head_no:
                errors.append(
                    f"[EVIDENCE:{eid}] 引文写错：article_ref（{e.get('article_ref')}）与原文开头条号（第{head_no}条）不一致"
                )
        surl = (e.get("source_url") or "").strip()
        if vmethod != "official_local_corpus":
            parsed = urlparse(surl)
            host = (parsed.hostname or "").lower()
            path_clean = (parsed.path or "").strip("/")
            if not host or not any(host.endswith(suf) or host == suf.lstrip(".") for suf in AUTHORITATIVE_DOMAIN_SUFFIXES):
                errors.append(
                    f"[EVIDENCE:{eid}] source_url 域名不在权威法源白名单内: {surl}"
                )
            elif not path_clean and not parsed.query:
                errors.append(
                    f"[EVIDENCE:{eid}] source_url 禁止仅填官网首页根目录，必须指向具体法规详情页: {surl}"
                )

    seen_ids: Set[str] = set()
    norm_grams: List[Tuple[str, Set[str]]] = []
    fingerprints: Dict[Tuple[str, Tuple[str, ...], Tuple[str, ...]], str] = {}

    for idx, q in enumerate(questions):
        qid = q.get("id", f"ITEM_{idx+1}")
        if qid in seen_ids:
            errors.append(f"[{qid}] 题目 id 重复")
        seen_ids.add(qid)

        # 1. Required fields
        req = [
            "id", "mode", "question_type", "topic_id", "points",
            "legal_elements", "fact_variables", "situation_dates",
            "knowledge_cutoff", "controversy_status", "material_refs",
            "evidence_refs", "stem", "answer", "reasoning", "review_status",
        ]
        missing = [k for k in req if k not in q or q[k] is None]
        if missing:
            errors.append(f"[{qid}] 缺少必填字段: {missing}")
            continue

        mode = q["mode"]
        qtype = q["question_type"]

        # 2. Controversy Gate & Viewpoint Showcase Guard
        if mode == "bar_exam_mock" and qtype in {"single_choice", "multi_choice", "indefinite_choice"} and q["controversy_status"] == "active_controversy":
            errors.append(f"[{qid}] 争议点拦截：无定调激烈学说争议（active_controversy）严禁进入法考客观题")
        if q["controversy_status"] == "viewpoint_showcase":
            if not (q.get("viewpoint_alignment") or "").strip():
                errors.append(f"[{qid}] 观点展示题缺少 viewpoint_alignment 立场说明")
            if qtype in {"single_choice", "multi_choice", "indefinite_choice"}:
                if not any(k in q.get("stem", "") for k in ["按照", "根据", "观点", "学说", "理论", "立场"]):
                    errors.append(f"[{qid}] 观点展示客观题必须在题干中显式给定立场前提或观点对比问法")

        # 2b. Real-Case Adaptation integrity check (prevent fake/empty claims)
        ca = q.get("case_adaptation")
        if ca and ca.get("adaptation_mode") == "real_case_adapted":
            if not (ca.get("real_case_source") or "").strip():
                errors.append(f"[{qid}] 宣称改编自真实案例（real_case_adapted）但缺少可核验的 real_case_source 出处")
            if not (ca.get("adaptation_notes") or "").strip():
                errors.append(f"[{qid}] 宣称改编自真实案例（real_case_adapted）但缺少 adaptation_notes 改编与复核说明")

        # 2c. Difficulty & knowledge_hops consistency check (prevent fake hard tags)
        diff = q.get("difficulty")
        hops = q.get("knowledge_hops")
        if diff == "hard":
            if (hops is not None and hops < 2) or len(q.get("legal_elements", [])) < 2:
                errors.append(
                    f"[{qid}] 难度标定不实：标记为 hard 的题目须至少包含 2 跳推理（knowledge_hops >= 2）且不少于 2 个要件"
                )
        elif diff == "medium" and hops is not None and hops < 2 and mode == "bar_exam_mock":
            warnings.append(f"[{qid}] 法考 medium 题建议至少 2 跳推理（当前 knowledge_hops={hops}），防滑向单点送分题")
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
                errors.append(
                    f"[{qid}] 素材类型与用途不匹配或禁止入库: {mid} (source_type={stype}, usage={usage})"
                )
            if mat.get("verification_status") == "unverified":
                errors.append(f"[{qid}] 书目/出处未核验（unverified）的材料不得进入生成引用: {mid}")
            perms = mat.get("permissions", {})
            if not perms.get("allow_tagging", False) or not perms.get("allow_citation", False):
                errors.append(f"[{qid}] 权限不允许标注或引用的材料不得进入生成引用: {mid}")

            # Cross-year & preresearch guard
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

        # 4. Evidence refs validation (dual-chain separation + temporal validity)
        ev_refs = q.get("evidence_refs", [])
        if not ev_refs:
            errors.append(f"[{qid}] 缺少 evidence_refs，缺法源证据的题严禁放行")
            continue

        has_binding_source = False
        has_transitional_source = False
        resolved_evs = []
        for eid in ev_refs:
            if eid in mat_map:
                errors.append(
                    f"[{qid}] 双链污染：素材/辅导书 ID ({eid}) 严禁填入 evidence_refs"
                )
                continue
            if eid not in ev_map:
                errors.append(f"[{qid}] evidence_refs 引用了未核验入库的证据 ID: {eid}")
                continue
            ev = ev_map[eid]
            resolved_evs.append(ev)
            if ev.get("evidence_type") in BINDING_EVIDENCE_TYPES:
                has_binding_source = True
            if "时间效力" in ev.get("title", "") or "溯及" in ev.get("text_excerpt", ""):
                has_transitional_source = True

        if not has_binding_source:
            errors.append(
                f"[{qid}] 证据层级不足：evidence_refs 必须包含至少一条有效法条/司法解释/指导性案例，不能仅凭普通案例或摘要"
            )

        # 4a. Check citation accuracy in reasoning & option rationales against locked evidence article numbers
        ev_art_nums = {extract_article_number(ev.get("article_ref", "")) for ev in resolved_evs}
        ev_art_nums.discard(-1)
        if ev_art_nums:
            cited_text = (q.get("reasoning") or "") + " " + " ".join(o.get("rationale", "") for o in (q.get("options") or []))
            cited_nums = {
                cn_or_arabic_to_int(m.group(1))
                for m in re.finditer(r"第([零〇一二两三四五六七八九十百千\d]+)条", cited_text)
            }
            unverified_cited = sorted(n for n in cited_nums if n > 0 and n not in ev_art_nums)
            if unverified_cited:
                errors.append(
                    f"[{qid}] 引文写错或漏核：解析中引用了未在 evidence_refs 核验入库的条号 {['第'+str(n)+'条' for n in unverified_cited]}（已核条号: {sorted(ev_art_nums)}）"
                )

        # 4b. Syllabus appendix scope check for bar_exam_mock (broad Civil/Commercial 2026 syllabus)
        if mode == "bar_exam_mock" and syllabus_statutes:
            for ev in resolved_evs:
                if ev.get("status") == "in_force" and ev.get("evidence_type") in {"statute", "judicial_interpretation", "administrative_regulation"}:
                    nt = normalize_law_title(ev.get("title", ""))
                    if nt and not any(nt in st or st in nt for st in syllabus_statutes):
                        msg = f"[{qid}] 法规范围核查：{ev['title']} 未匹配2026广义民商法大纲附录法规目录，请确认是否超纲或属其他学科"
                        if strict_syllabus:
                            errors.append(msg)
                        else:
                            warnings.append(msg)

        # 5. Three-time-field & current-law-only validation (no old-law corpus; key dates required & >= effective_date)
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
            try:
                if not (sd.get("date") or "").strip():
                    errors.append(f"[{qid}] 关键日期缺失：事件 '{sd.get('event')}' 缺少 date")
                    continue
                sit_dates.append((sd["event"], parse_date(sd["date"])))
            except Exception:
                errors.append(f"[{qid}] situation_dates 日期非法: {sd}")

        if sit_dates and resolved_evs:
            min_sit = min(d for _, d in sit_dates)
            for ev in resolved_evs:
                eid = ev["evidence_id"]
                if ev.get("status") == "not_yet_effective":
                    errors.append(f"[{qid}] 禁止提前适用尚未生效的条文: {eid}")
                if ev.get("status") in {"repealed", "amended"} or ev.get("expiry_or_replaced_date"):
                    errors.append(
                        f"[{qid}] 只考现行法拦截：证据 {eid} 状态为 {ev.get('status')}（或已废止/替代），本 Skill 只考现行有效法、不建旧法库"
                    )
                try:
                    eff_dt = parse_date(ev["effective_date"])
                except Exception:
                    errors.append(f"[{qid}] 证据 {eid} effective_date 格式非法")
                    continue
                if kc_dt and eff_dt > kc_dt:
                    errors.append(
                        f"[{qid}] 证据 {eid} 施行日 ({ev['effective_date']}) 晚于知识截止日 ({kc})"
                    )
                if min_sit < eff_dt:
                    errors.append(
                        f"[{qid}] 关键日期早于施行日拦截：案情最早关键日期 ({min_sit.strftime('%Y-%m-%d')}) 早于现行法证据 {eid} 施行日 ({ev['effective_date']})"
                    )

        # 5b. Blind-review staleness / fact-modification guard ("改了关键事实却没重审")
        br = q.get("blind_review")
        rstat = q.get("review_status")
        cur_fact_hash = compute_fact_hash(q)
        if br:
            rev_hash = br.get("reviewed_fact_hash")
            if not rev_hash:
                errors.append(f"[{qid}] 盲审记录缺少 reviewed_fact_hash（无法验证盲审后关键事实是否被改动）")
            elif rev_hash != cur_fact_hash:
                errors.append(
                    f"[{qid}] 改了关键事实却没重审拦截：当前关键事实指纹 ({cur_fact_hash}) 与盲审记录指纹 ({rev_hash}) 不一致，须重新执行遮答案独立盲审"
                )
        if rstat in {"l2_blind_passed", "l3_human_approved"}:
            if not br or br.get("matched") is not True:
                errors.append(f"[{qid}] 状态标为 {rstat} 但缺少通过的 blind_review 记录")

        # 6. Question-type specific validation
        if qtype in {"single_choice", "multi_choice", "indefinite_choice"}:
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
                    errors.append(
                        f"[{qid}] rubric 给分项总分 ({total_rubric_pts}) 与题目分值 ({q['points']}) 不一致"
                    )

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
                errors.append(
                    f"[{qid}] 去实体化查重未通过：与 {prev_id} 的相似度为 {sim:.2f} (>= {strict_similarity})，疑似换皮题"
                )
        norm_grams.append((qid, cur_grams))

        fp = (mode, tuple(sorted(q["legal_elements"])), tuple(sorted(q["fact_variables"])))
        if fp in fingerprints:
            errors.append(
                f"[{qid}] 要件组合指纹重复：与 {fingerprints[fp]} 的 legal_elements 与 fact_variables 完全重合"
            )
        else:
            fingerprints[fp] = qid

    # Batch-level difficulty mix warning for large bar exam objective batches
    if len(bar_obj_difficulties) >= 10:
        easy_ratio = bar_obj_difficulties.count("easy") / len(bar_obj_difficulties)
        if easy_ratio > 0.35:
            warnings.append(
                f"[DIFFICULTY_MIX] 法考客观题 easy 占比过高 ({easy_ratio:.0%} > 35%)，建议按真题标准控制在 20% 以内并增加双跳/跨章嵌套题"
            )

    # Blueprint alignment check if provided
    if blueprint:
        bp_total = float(blueprint.get("exam_conditions", {}).get("total_points", 0))
        q_total = sum(float(q.get("points", 0)) for q in questions)
        if bp_total and abs(bp_total - q_total) > 1e-6:
            warnings.append(f"[BLUEPRINT] 题目总分 ({q_total}) 与蓝图总分 ({bp_total}) 不同（若为双模式合并批次可忽略）")

    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="L1 Deterministic Exam Validator")
    parser.add_argument("--questions", required=True)
    parser.add_argument("--materials", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--blueprint", required=False)
    parser.add_argument("--similarity", type=float, default=0.65)
    parser.add_argument("--strict-syllabus", action="store_true", help="Upgrade out-of-syllabus statute warnings to hard errors")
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

    errors, warnings = validate_batch(questions, materials, evidence, blueprint, args.similarity, args.strict_syllabus)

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
