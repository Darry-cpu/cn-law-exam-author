#!/usr/bin/env python3
"""
Whitelist-based Word Exporter with Post-Export Anti-Leak Assertion.
Generates 3 completely independent .docx artifacts:
  1. 01_学生卷.docx          (strictly built ONLY from allowed student fields)
  2. 02_教师答案与评分表.docx  (answers, option rationales, evidence, rubrics)
  3. 03_内部审校记录.docx      (materials, evidence versions, blind review, audit trail)
"""

import argparse
import json
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, List

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_exam import compute_fact_hash


def configure_chinese_doc(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "SimSun"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.font.size = Pt(10.5)
    # Scrub core metadata
    cp = doc.core_properties
    cp.author = ""
    cp.comments = ""
    cp.keywords = ""
    cp.subject = ""
    cp.last_modified_by = ""


def add_heading_zh(doc: Document, text: str, level: int = 1, center: bool = False) -> None:
    p = doc.add_paragraph()
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(text)
    run.bold = True
    run.font.name = "SimHei"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    run.font.size = Pt(16 if level == 1 else (13 if level == 2 else 11))
    p.paragraph_format.space_before = Pt(8 if level > 1 else 4)
    p.paragraph_format.space_after = Pt(4)


def add_para_zh(doc: Document, text: str, bold_prefix: str = "", indent: bool = False) -> None:
    p = doc.add_paragraph()
    if indent:
        p.paragraph_format.first_line_indent = Pt(21)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(3)
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        r0.bold = True
        r0.font.name = "SimSun"
        r0._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    r1 = p.add_run(text)
    r1.font.name = "SimSun"
    r1._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


def export_student_docx(
    questions: List[Dict[str, Any]],
    blueprint: Dict[str, Any],
    whitelist: Dict[str, Any],
    out_path: Path,
    release_mode: str = "formal",
) -> None:
    """Build student paper strictly from whitelist fields ONLY."""
    doc = Document()
    configure_chinese_doc(doc)

    title = blueprint.get("title", "法学专项测试卷")
    suffix = "（学生卷）" if release_mode == "formal" else "（学生卷·试制稿）"
    add_heading_zh(doc, title + suffix, level=1, center=True)
    if release_mode == "trial":
        add_para_zh(doc, "本文件尚未完成全部独立盲审与终审复核，仅供内部试制审阅，严禁作为正式考试试卷发放！", bold_prefix="【试制稿警示】")
    cond = blueprint.get("exam_conditions", {})
    add_para_zh(
        doc,
        f"作答方式：{cond.get('book_policy', 'closed_book')}  |  "
        f"建议时长：{cond.get('duration_minutes', 90)} 分钟  |  "
        f"卷面总分：{sum(float(q['points']) for q in questions):g} 分",
    )
    add_para_zh(doc, "说明：本卷仅供作答使用。法考专项模拟题与本科期末样题已分别标明模式与分值。")

    # Group by all 9 supported question_types in standard exam order
    singles = [q for q in questions if q["question_type"] == "single_choice"]
    multis = [q for q in questions if q["question_type"] == "multi_choice"]
    indefs = [q for q in questions if q["question_type"] == "indefinite_choice"]
    terms = [q for q in questions if q["question_type"] == "term_definition"]
    dists = [q for q in questions if q["question_type"] == "distinction"]
    comms = [q for q in questions if q["question_type"] == "statute_commentary"]
    shorts = [q for q in questions if q["question_type"] == "short_answer"]
    cases = [q for q in questions if q["question_type"] == "case_analysis"]
    essays = [q for q in questions if q["question_type"] == "essay"]

    cn_nums = ["一", "二", "三", "四", "五", "六", "七", "八", "九"]
    sec_idx = 0

    def render_objective_group(items: List[Dict[str, Any]], heading: str, instruction: str) -> None:
        nonlocal sec_idx
        if not items:
            return
        pts_sum = sum(float(x["points"]) for x in items)
        add_heading_zh(doc, f"{cn_nums[sec_idx]}、{heading}（共 {len(items)} 题，共 {pts_sum:g} 分）", level=2)
        sec_idx += 1
        add_para_zh(doc, instruction)
        seen_groups = set()
        for idx, q in enumerate(items, 1):
            gid = q.get("case_group_id")
            if gid and gid not in seen_groups and q.get("shared_stem"):
                seen_groups.add(gid)
                add_para_zh(doc, q["shared_stem"], bold_prefix=f"【共用案情 {gid}】")
            mode_tag = "法考原创专项模拟" if q["mode"] == "bar_exam_mock" else "本科期末样题"
            pre_tag = f"·{q.get('baseline_year')}基准预研" if q.get("is_preresearch") else ""
            add_para_zh(
                doc,
                f"{q['stem']}",
                bold_prefix=f"{idx}. 【{mode_tag}{pre_tag}｜{q['points']:g}分】",
            )
            for opt in q.get("options", []):
                # WHITELIST ONLY: key + text
                add_para_zh(doc, f"    {opt['key']}. {opt['text']}")

    render_objective_group(
        singles,
        "单项选择题",
        "作答要求：每题所设选项中只有一个正确选项，多选、错选或不选均不得分。",
    )
    render_objective_group(
        multis,
        "多项选择题",
        "作答要求：每题所设选项中至少有两个正确选项，多选、少选、错选或不选均不得分。",
    )
    render_objective_group(
        indefs,
        "不定项选择题",
        "作答要求：每题所设选项中至少有一个正确选项，多选、少选、错选或不选均不得分。",
    )

    def render_simple_subjective(items: List[Dict[str, Any]], heading: str, prefix_label: str, blank_lines: str = "\n\n") -> None:
        nonlocal sec_idx
        if not items:
            return
        pts_sum = sum(float(x["points"]) for x in items)
        add_heading_zh(doc, f"{cn_nums[sec_idx]}、{heading}（共 {len(items)} 题，共 {pts_sum:g} 分）", level=2)
        sec_idx += 1
        for idx, q in enumerate(items, 1):
            mode_tag = "法考原创专项模拟" if q["mode"] == "bar_exam_mock" else "本科期末样题"
            add_para_zh(doc, f"{q['stem']}", bold_prefix=f"{prefix_label}{idx}. 【{mode_tag}｜{q['points']:g}分】")
            for sq in q.get("sub_questions", []):
                add_para_zh(doc, f"    {sq}")
            add_para_zh(doc, blank_lines)

    render_simple_subjective(terms, "名词解释", "", "\n")
    render_simple_subjective(dists, "概念辨析题", "", "\n\n")
    render_simple_subjective(comms, "法条评析题", "", "\n\n")
    render_simple_subjective(shorts, "简答题", "", "\n\n")

    if cases:
        pts_sum = sum(float(x["points"]) for x in cases)
        add_heading_zh(doc, f"{cn_nums[sec_idx]}、案例分析题（共 {len(cases)} 题，共 {pts_sum:g} 分）", level=2)
        sec_idx += 1
        for idx, q in enumerate(cases, 1):
            mode_tag = "法考原创专项模拟" if q["mode"] == "bar_exam_mock" else "本科期末样题"
            pre_tag = f"·{q.get('baseline_year')}基准预研" if q.get("is_preresearch") else ""
            add_para_zh(
                doc,
                f"{q['stem']}",
                bold_prefix=f"案例 {idx}. 【{mode_tag}{pre_tag}｜{q['points']:g}分】",
            )
            add_para_zh(doc, "请根据案情回答以下问题：", bold_prefix="【问题】")
            for sq in q.get("sub_questions", []):
                add_para_zh(doc, f"    {sq}")
            add_para_zh(doc, "\n\n")

    if essays:
        pts_sum = sum(float(x["points"]) for x in essays)
        add_heading_zh(doc, f"{cn_nums[sec_idx]}、论述题（共 {len(essays)} 题，共 {pts_sum:g} 分）", level=2)
        sec_idx += 1
        for idx, q in enumerate(essays, 1):
            mode_tag = "法考原创专项模拟" if q["mode"] == "bar_exam_mock" else "本科期末样题"
            add_para_zh(doc, f"{q['stem']}", bold_prefix=f"论述 {idx}. 【{mode_tag}｜{q['points']:g}分】")
            add_para_zh(doc, "\n\n\n")

    doc.save(str(out_path))

    # Post-export anti-leak assertion
    assert_student_docx_clean(out_path, whitelist.get("student_paper_forbidden_keywords", []))


def assert_student_docx_clean(docx_path: Path, forbidden_keywords: List[str]) -> None:
    """Verify zero comments, zero hidden text, zero tracked changes, zero leaked keywords."""
    with zipfile.ZipFile(docx_path, "r") as zf:
        names = set(zf.namelist())
        if "word/comments.xml" in names:
            docx_path.unlink(missing_ok=True)
            raise RuntimeError("ANTI-LEAK FAIL: 学生卷包含批注文件 word/comments.xml")
        xml_content = zf.read("word/document.xml").decode("utf-8", errors="ignore")
        if "<w:vanish" in xml_content:
            docx_path.unlink(missing_ok=True)
            raise RuntimeError("ANTI-LEAK FAIL: 学生卷包含隐藏文字标签 <w:vanish>")
        if "<w:ins " in xml_content or "<w:del " in xml_content:
            docx_path.unlink(missing_ok=True)
            raise RuntimeError("ANTI-LEAK FAIL: 学生卷包含修订痕迹 <w:ins>/<w:del>")

    # Plain text scan
    doc = Document(str(docx_path))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    for kw in forbidden_keywords:
        if kw in full_text:
            docx_path.unlink(missing_ok=True)
            raise RuntimeError(f"ANTI-LEAK FAIL: 学生卷正文命中禁词 '{kw}'")


def export_teacher_docx(
    questions: List[Dict[str, Any]],
    blueprint: Dict[str, Any],
    ev_map: Dict[str, Dict[str, Any]],
    out_path: Path,
    release_mode: str = "formal",
) -> None:
    doc = Document()
    configure_chinese_doc(doc)

    title = blueprint.get("title", "法学专项测试卷")
    suffix = "（教师答案与评分表）" if release_mode == "formal" else "（教师答案与评分表·试制稿）"
    add_heading_zh(doc, title + suffix, level=1, center=True)
    if release_mode == "trial":
        add_para_zh(doc, "本文件为未审完试制稿，待独立盲审全部通过后方可正式出卷。", bold_prefix="【试制稿警示】")

    for idx, q in enumerate(questions, 1):
        mode_tag = "法考原创专项模拟" if q["mode"] == "bar_exam_mock" else "本科期末样题"
        add_heading_zh(
            doc,
            f"第 {idx} 题（{q['id']}｜{mode_tag}｜{q['question_type']}｜{q['points']:g}分）",
            level=2,
        )
        add_para_zh(doc, ", ".join(q["answer"]), bold_prefix="【参考答案】")
        if q.get("options"):
            add_para_zh(doc, "", bold_prefix="【逐项解析】")
            for opt in q["options"]:
                mark = "✓" if opt["is_correct"] else "✗"
                add_para_zh(doc, f"[{mark}] {opt['key']}项：{opt['rationale']}")
        add_para_zh(doc, q["reasoning"], bold_prefix="【核心法理与论证】")

        # Cited verified evidence WITH version, effective date, doc_number, official/pkulaw URL, and verbatim text
        add_para_zh(doc, "", bold_prefix="【适用法源依据（含版本与官方/法宝核验链接）】")
        for eid in q.get("evidence_refs", []):
            ev = ev_map.get(eid)
            if ev:
                doc_no = f"｜文号：{ev['doc_number']}" if ev.get("doc_number") else ""
                add_para_zh(
                    doc,
                    f"{ev['title']} {ev['article_ref']}（版本/时效：{ev.get('version', '现行有效')}{doc_no}｜"
                    f"公布：{ev.get('promulgation_date', '')}｜施行：{ev['effective_date']}｜核验方式：{ev.get('verification_method', '')}）\n"
                    f"  官方/法宝核验链接：{ev.get('source_url', '')}\n"
                    f"  核验原文：{ev.get('text_excerpt', '')}",
                    bold_prefix=f"  • [{eid}] ",
                )

        if q.get("rubric"):
            rb = q["rubric"]
            add_para_zh(
                doc,
                f"框架：{rb['framework']}；开闭卷要求：{rb['book_policy']}；防重复扣分：{rb['no_double_penalty_rule']}",
                bold_prefix="【评分表总则】",
            )
            for c in rb.get("criteria", []):
                add_para_zh(
                    doc,
                    f"{c['sub_question']} - {c['issue']}（上限 {c['max_points']:g} 分）\n"
                    f"  满分标准：{c['full_credit']}\n"
                    f"  部分分：{c['partial_credit']}\n"
                    f"  替代论证：{c.get('alternative_arguments', '无')}",
                )

    doc.save(str(out_path))


def export_audit_docx(
    questions: List[Dict[str, Any]],
    blueprint: Dict[str, Any],
    ev_map: Dict[str, Dict[str, Any]],
    mat_map: Dict[str, Dict[str, Any]],
    out_path: Path,
) -> None:
    doc = Document()
    configure_chinese_doc(doc)

    add_heading_zh(doc, blueprint.get("title", "专项试制") + "（内部审校记录）", level=1, center=True)
    add_para_zh(
        doc,
        f"蓝图ID：{blueprint.get('blueprint_id')} | 知识截止日：{blueprint.get('knowledge_cutoff')} | "
        f"题量：{len(questions)} 题 | 提示：正式成卷仍须经 L3 人工审校签字。",
        bold_prefix="【批次概览】",
    )

    add_heading_zh(doc, "一、逐题双链溯源与盲审记录", level=2)
    for q in questions:
        m_desc = ", ".join(
            f"{m['material_id']}({m['usage']}@{m['ref_location']})" for m in q.get("material_refs", [])
        ) or "无"
        e_desc = ", ".join(q.get("evidence_refs", []))
        br = q.get("blind_review") or {}
        sd = ", ".join(f"{x['event']}:{x['date']}" for x in q.get("situation_dates", []))
        add_para_zh(
            doc,
            f"模式={q['mode']} | 状态={q['review_status']} | 争议度={q['controversy_status']} | "
            f"预研={q.get('is_preresearch', False)}\n"
            f"  案情时点：{sd} | 知识截止日：{q['knowledge_cutoff']}\n"
            f"  素材链 material_refs：{m_desc}\n"
            f"  证据链 evidence_refs：{e_desc}\n"
            f"  要件指纹：{q['legal_elements']} / 事实变量：{q['fact_variables']}\n"
            f"  L2 盲审：matched={br.get('matched')} | solver_answer={br.get('solver_answer')} | 备注={br.get('notes', '')}",
            bold_prefix=f"[{q['id']}] ",
        )

    add_heading_zh(doc, "二、本批次引用法源核验表", level=2)
    used_eids = sorted({eid for q in questions for eid in q.get("evidence_refs", [])})
    for eid in used_eids:
        ev = ev_map.get(eid)
        if ev:
            add_para_zh(
                doc,
                f"{ev['title']} {ev['article_ref']} | 机关：{ev['issuing_authority']} | "
                f"公布：{ev['promulgation_date']} | 施行：{ev['effective_date']} | "
                f"核验日：{ev['verified_at']} | 链接：{ev['source_url']}",
                bold_prefix=f"[{eid}] ",
            )

    doc.save(str(out_path))


def check_formal_readiness(questions: List[Dict[str, Any]]) -> List[str]:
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
        cur_hash = compute_fact_hash(q)
        if br.get("reviewed_fact_hash") != cur_hash:
            blockers.append(
                f"[{qid}] 改了关键事实却没重审（当前指纹={cur_hash} != 盲审指纹={br.get('reviewed_fact_hash')}），禁止正式出卷"
            )
    return blockers


def main() -> int:
    parser = argparse.ArgumentParser(description="Export leak-free Student/Teacher/Audit DOCX files")
    parser.add_argument("--questions", required=True)
    parser.add_argument("--blueprint", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--materials", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument(
        "--release-mode",
        choices=["formal", "trial"],
        default="formal",
        help="formal=正式出卷（须全部通过独立盲审且指纹新鲜）；trial=试制稿（未审完时仅允许此模式）",
    )
    parser.add_argument(
        "--whitelist",
        default=str(Path(__file__).resolve().parent.parent / "templates" / "export-whitelist.json"),
    )
    args = parser.parse_args()

    questions = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    blueprint = json.loads(Path(args.blueprint).read_text(encoding="utf-8"))
    evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
    materials = json.loads(Path(args.materials).read_text(encoding="utf-8"))
    whitelist = json.loads(Path(args.whitelist).read_text(encoding="utf-8"))

    if isinstance(questions, dict) and "questions" in questions:
        questions = questions["questions"]
    if isinstance(evidence, dict) and "evidence" in evidence:
        evidence = evidence["evidence"]
    if isinstance(materials, dict) and "materials" in materials:
        materials = materials["materials"]

    if args.release_mode == "formal":
        blockers = check_formal_readiness(questions)
        if blockers:
            print("EXPORT BLOCKED (formal release denied; use --release-mode trial for draft preview):", file=sys.stderr)
            for b in blockers:
                print("  BLOCK:", b, file=sys.stderr)
            return 1

    ev_map = {e["evidence_id"]: e for e in evidence}
    mat_map = {m["material_id"]: m for m in materials}

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    tag = "" if args.release_mode == "formal" else "_试制稿"
    p_student = out_dir / f"01_学生卷{tag}.docx"
    p_teacher = out_dir / f"02_教师答案与评分表{tag}.docx"
    p_audit = out_dir / f"03_内部审校记录{tag}.docx"

    export_student_docx(questions, blueprint, whitelist, p_student, release_mode=args.release_mode)
    export_teacher_docx(questions, blueprint, ev_map, p_teacher, release_mode=args.release_mode)
    export_audit_docx(questions, blueprint, ev_map, mat_map, p_audit)

    print(f"EXPORT PASS (mode={args.release_mode}, anti-leak assertions passed):")
    print(" ", p_student)
    print(" ", p_teacher)
    print(" ", p_audit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
