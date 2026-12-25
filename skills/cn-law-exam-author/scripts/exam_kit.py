#!/usr/bin/env python3
"""
Deterministic Exam Authoring Kit (exam_kit.py) for cn-law-exam-author (Python stdlib only).
Designed for weak-model resilience and low-token operation:
  1. scaffold : Create minimal, exact-schema starter JSON templates in workspace (eliminates field typos)
  2. mask     : Mechanically strip answers/rationales/rubrics/materials into zero-leak Blind Solver input JSON
  3. stamp    : Mechanically verify Blind Solver output against answers & stamp reviewed_fact_hash
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_exam import OBJECTIVE_TYPES, compute_fact_hash, ensure_utf8_stdio


def _load_list(path: Path, key: str) -> List[Dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and key in data:
        return data[key]
    if isinstance(data, list):
        return data
    raise ValueError(f"{path} 须为 JSON 数组或包含 '{key}' 数组的对象")


def cmd_scaffold(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    is_bar = args.mode == "bar_exam_mock"

    blueprint = {
        "blueprint_id": "BP_2026_CUSTOM_01" if is_bar else "BP_UNDERGRAD_01",
        "mode": args.mode,
        "channel": "fast_pilot",
        "title": "2026年法考原创专项模拟卷（试制）" if is_bar else "法学本科期末测试卷（试制）",
        "target_year": 2026 if is_bar else None,
        "baseline_year": 2026 if is_bar else None,
        "is_preresearch": False,
        "syllabus_version": "2026年司法部《国家统一法律职业资格考试大纲》" if is_bar else None,
        "course_name": None if is_bar else "请填写课程名称",
        "course_chapters": [] if is_bar else ["第一章", "第二章"],
        "topic_scope": ["请填写考查专题"],
        "knowledge_cutoff": "2026-06-01",
        "question_plan": [{"question_type": "single_choice", "count": 1, "points_each": 2}],
        "exam_conditions": {"book_policy": "closed_book", "duration_minutes": 60, "total_points": 2},
        "is_example_blueprint": True,
    }
    materials = [
        {
            "material_id": "MAT_SYL_2026" if is_bar else "MAT_COURSE_SYL",
            "source_type": "syllabus" if is_bar else "course_syllabus",
            "usage": "scope_lock" if is_bar else "course_scope_lock",
            "title": "2026年国家统一法律职业资格考试大纲" if is_bar else "本科课程教学大纲",
            "material_year": 2026,
            "verification_status": "verified",
            "permissions": {"allow_tagging": True, "allow_external_model": True, "allow_citation": True, "allow_distribution": False},
        }
    ]
    evidence = [
        {
            "evidence_id": "EV_DEMO_1",
            "evidence_type": "statute",
            "issuing_authority": "全国人民代表大会",
            "title": "请填经pkulaw-search核验的现行法规全称",
            "version": "现行有效版",
            "doc_number": "主席令第X号",
            "article_ref": "第X条",
            "promulgation_date": "2020-05-28",
            "effective_date": "2021-01-01",
            "expiry_or_replaced_date": None,
            "status": "in_force",
            "verified_at": "2026-12-26",
            "verification_method": "pkulaw_mcp_fulltext",
            "verbatim_quote": True,
            "source_url": "https://www.pkulaw.com/chl/<gid>.html?way=mcp#tiao_X",
            "text_excerpt": "第X条 请粘贴官方逐字原文...",
        }
    ]
    questions = [
        {
            "id": "Q01",
            "mode": args.mode,
            "question_type": "single_choice",
            "topic_id": "请填写专题ID如civil.guarantee.recourse",
            "points": 2.0,
            "difficulty": "medium",
            "knowledge_hops": 2,
            "target_year": 2026 if is_bar else None,
            "baseline_year": 2026 if is_bar else None,
            "is_preresearch": False,
            "legal_elements": ["要件一", "要件二"],
            "fact_variables": ["关键事实变量一", "关键事实变量二"],
            "situation_dates": [{"event": "关键事实发生", "date": "2025-05-01"}],
            "knowledge_cutoff": "2026-06-01",
            "controversy_status": "settled",
            "material_refs": [{"material_id": materials[0]["material_id"], "usage": materials[0]["usage"], "ref_location": "对应章节"}],
            "evidence_refs": ["EV_DEMO_1"],
            "stem": "2025年5月1日，请填写客观事实案情（不剧透法律定性）……关于本案，下列哪一选项是正确的？",
            "options": [
                {"key": "A", "text": "选项A（四项字数尽量均衡，勿写裸条号）", "is_correct": True, "rationale": "正确。依第X条……"},
                {"key": "B", "text": "选项B（勿用一律/绝对等机械绝对词）", "is_correct": False, "rationale": "错误。依第X条……"},
                {"key": "C", "text": "选项C（基于易混要件设陷阱）", "is_correct": False, "rationale": "错误。依第X条……"},
                {"key": "D", "text": "选项D（基于顺位/主体/期限设陷阱）", "is_correct": False, "rationale": "错误。依第X条……"},
            ],
            "answer": ["A"],
            "reasoning": "依第X条逐项论证……",
            "rubric": None,
            "review_status": "draft",
            "blind_review": None,
        }
    ]

    for fname, obj in [
        ("blueprint.json", blueprint),
        ("materials.json", materials),
        ("verified_evidence_store.json", evidence),
        ("questions.json", questions),
    ]:
        (out_dir / fname).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SCAFFOLD OK -> {out_dir} (blueprint.json, materials.json, verified_evidence_store.json, questions.json)")
    return 0


def cmd_mask(args: argparse.Namespace) -> int:
    questions = _load_list(Path(args.questions), "questions")
    evidence = _load_list(Path(args.evidence), "evidence")
    ev_map = {e["evidence_id"]: e for e in evidence}
    chunk_size = max(0, int(args.chunk_size or 0))

    chunks = [questions[i : i + chunk_size] for i in range(0, len(questions), chunk_size)] if chunk_size else [questions]
    out_base = Path(args.out)
    out_base.parent.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []

    for ci, subset in enumerate(chunks, 1):
        used_eids: List[str] = []
        masked_qs: List[Dict[str, Any]] = []
        for q in subset:
            for eid in q.get("evidence_refs", []):
                if eid in ev_map and eid not in used_eids:
                    used_eids.append(eid)
            mq: Dict[str, Any] = {
                "id": q["id"],
                "mode": q.get("mode"),
                "question_type": q["question_type"],
                "topic_id": q.get("topic_id"),
                "situation_dates": q.get("situation_dates", []),
                "knowledge_cutoff": q.get("knowledge_cutoff"),
                "stem": q.get("stem", ""),
                "evidence_refs": q.get("evidence_refs", []),
            }
            if q.get("shared_stem"):
                mq["shared_stem"] = q["shared_stem"]
            if q.get("sub_questions"):
                mq["sub_questions"] = q["sub_questions"]
            if q.get("options"):
                # WHITELIST ONLY: key + text (strictly strip is_correct & rationale!)
                mq["options"] = [{"key": o["key"], "text": o["text"]} for o in q["options"]]
            masked_qs.append(mq)

        locked_ev = [
            {k: ev_map[eid].get(k) for k in ("evidence_id", "title", "version", "article_ref", "effective_date", "status", "text_excerpt")}
            for eid in used_eids
        ]
        payload = {
            "instructions": (
                "你是无历史上下文的独立盲审裁判（Blind Solver），输入已严格剥离答案与解析。"
                "请仅凭题干与锁定法源逐题独立作答并输出严格 JSON 数组，每项包含："
                "question_id, solver_answer(数组), is_unique_answer(bool), missing_facts(数组), "
                "difficulty_rating(1-5整数), is_trivial_statute_recital(bool), quality_flags(数组), brief_reasoning。"
            ),
            "questions": masked_qs,
            "locked_evidence": locked_ev,
        }
        target = out_base if len(chunks) == 1 else out_base.with_name(f"{out_base.stem}_part{ci}{out_base.suffix}")
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        written.append(target)

    print(f"MASK OK: {len(questions)} question(s) -> {[str(p) for p in written]}")
    return 0


def cmd_stamp(args: argparse.Namespace) -> int:
    q_path = Path(args.questions)
    questions = _load_list(q_path, "questions")
    raw_br = json.loads(Path(args.blind_report).read_text(encoding="utf-8"))
    if isinstance(raw_br, dict):
        reports = raw_br.get("results") or raw_br.get("blind_reviews") or [raw_br]
    else:
        reports = raw_br
    br_map = {(r.get("question_id") or r.get("id")): r for r in reports if isinstance(r, dict)}

    passed = 0
    rejected = 0
    for q in questions:
        qid = q["id"]
        rep = br_map.get(qid)
        if not rep:
            continue
        s_ans = rep.get("solver_answer")
        if isinstance(s_ans, str):
            s_ans = [s_ans]
        s_ans = s_ans or []
        is_obj = q.get("question_type") in OBJECTIVE_TYPES
        ans_ok = (sorted(s_ans) == sorted(q.get("answer") or [])) if is_obj else bool(rep.get("matched", True))
        uniq_ok = rep.get("is_unique_answer") is not False
        facts_ok = not bool(rep.get("missing_facts"))
        trivial_bad = q.get("mode") == "bar_exam_mock" and q.get("difficulty") in {"medium", "hard"} and rep.get("is_trivial_statute_recital") is True
        all_ok = ans_ok and uniq_ok and facts_ok and (not trivial_bad)

        q["blind_review"] = {
            "solver_model": args.solver_model or rep.get("solver_model") or "blind-solver-subagent",
            "solver_answer": s_ans,
            "matched": bool(ans_ok),
            "is_unique_answer": bool(uniq_ok),
            "missing_facts": rep.get("missing_facts") or [],
            "difficulty_rating": rep.get("difficulty_rating"),
            "is_trivial_statute_recital": bool(rep.get("is_trivial_statute_recital", False)),
            "quality_flags": rep.get("quality_flags") or [],
            "reviewed_fact_hash": compute_fact_hash(q),
            "notes": rep.get("brief_reasoning") or rep.get("notes") or "",
        }
        if all_ok:
            q["review_status"] = "l2_blind_passed"
            q.pop("rejection_reasons", None)
            passed += 1
        else:
            reasons = []
            if not ans_ok:
                reasons.append(f"盲审答案不一致: solver={s_ans} != answer={q.get('answer')}")
            if not uniq_ok:
                reasons.append("存在双解或无解风险")
            if not facts_ok:
                reasons.append(f"缺失关键事实: {rep.get('missing_facts')}")
            if trivial_bad:
                reasons.append("被判定为直白法条复述题，不符合法考中高难标准")
            q["review_status"] = "rejected"
            q["rejection_reasons"] = reasons
            rejected += 1

    out_path = Path(args.out) if args.out else q_path
    out_path.write_text(json.dumps(questions, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"STAMP DONE -> {out_path} | passed={passed}, rejected={rejected}")
    return 0 if rejected == 0 else 1


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Weak-model-safe Exam Kit (scaffold / mask / stamp)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sc = sub.add_parser("scaffold", help="Generate starter workspace JSON templates")
    p_sc.add_argument("--mode", choices=["bar_exam_mock", "undergrad_final"], default="bar_exam_mock")
    p_sc.add_argument("--out-dir", required=True)
    p_sc.set_defaults(func=cmd_scaffold)

    p_mk = sub.add_parser("mask", help="Mechanically build zero-leak Blind Solver input JSON")
    p_mk.add_argument("--questions", required=True)
    p_mk.add_argument("--evidence", required=True)
    p_mk.add_argument("--out", required=True)
    p_mk.add_argument("--chunk-size", type=int, default=0, help="Split into chunks of N questions for parallel blind review")
    p_mk.set_defaults(func=cmd_mask)

    p_st = sub.add_parser("stamp", help="Verify Blind Solver report and stamp reviewed_fact_hash")
    p_st.add_argument("--questions", required=True)
    p_st.add_argument("--blind-report", required=True)
    p_st.add_argument("--out", default=None)
    p_st.add_argument("--solver-model", default=None)
    p_st.set_defaults(func=cmd_stamp)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
