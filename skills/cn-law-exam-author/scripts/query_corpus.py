#!/usr/bin/env python3
"""
Unified Corpus Retrieval Script for cn-law-exam-author.
Works OUT-OF-THE-BOX for any GitHub user (zero private PDFs needed) by querying built-in
open-source Civil & Commercial knowledge packs (knowledge/), and automatically enriches
results if an optional local private SQLite index is present!

Zero external dependencies for search (Python stdlib only).
Optional --slice-chapter uses pypdf to extract 3-8 scanned pages from user's local Nine-Volume PDF.
"""

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


SKILL_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = SKILL_ROOT / "knowledge"

SUBJECT_ALIASES = {
    "civil": "civil", "民法": "civil",
    "commercial": "commercial", "商法": "commercial",
    "ip": "ip", "知产": "ip", "知识产权": "ip", "知识产权法": "ip",
    "economic": "economic", "经济": "economic", "经济法": "economic",
    "environmental": "environmental", "环境": "environmental", "环境法": "environmental", "环境资源法": "environmental",
    "labor": "labor", "劳动": "labor", "劳动法": "labor", "劳动与社会保障法": "labor",
}


def norm_subject(s: Optional[str]) -> Optional[str]:
    if not s:
        return None
    return SUBJECT_ALIASES.get(s.strip().lower(), SUBJECT_ALIASES.get(s.strip(), s.strip()))


def find_private_db(explicit: Optional[str]) -> Optional[Path]:
    if explicit:
        p = Path(explicit)
        return p if p.exists() else None
    env_p = os.environ.get("CN_LAW_PRIVATE_INDEX")
    if env_p and Path(env_p).exists():
        return Path(env_p)
    # Check conventional sibling workspace path (portable)
    candidates = [
        SKILL_ROOT.parent / "cn-law-exam-workspace" / "index" / "civil_commercial_private.sqlite",
        Path.home() / ".gemini" / "antigravity" / "scratch" / "cn-law-exam-workspace" / "index" / "civil_commercial_private.sqlite",
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


def search_builtin_knowledge(keyword: str, subject: Optional[str]) -> Dict[str, Any]:
    syl_path = KNOWLEDGE_DIR / "civil_commercial_syllabus_2026.json"
    dna_path = KNOWLEDGE_DIR / "civil_commercial_exam_dna.json"
    result: Dict[str, Any] = {
        "syllabus_matches": [],
        "statute_matches": [],
        "exam_dna_matches": [],
        "prep_book_errata_warnings": [],
    }

    kws = [k.strip() for k in keyword.replace("，", " ").replace(",", " ").split() if k.strip()]

    nsub = norm_subject(subject)
    if syl_path.exists():
        syl = json.loads(syl_path.read_text(encoding="utf-8"))
        for s in syl.get("subjects", []):
            if nsub and nsub != s["subject_code"]:
                continue
            for ch in s.get("chapters", []):
                ch_blob = ch["title"] + " " + " ".join(ch.get("basic_requirements", [])) + " " + " ".join(
                    sec["title"] + " " + sec.get("topics_text", "") for sec in ch.get("sections", [])
                )
                score = sum(1 for k in kws if k in ch_blob)
                if score > 0 or not kws:
                    matched_secs = [
                        {"section": f"{sec['section_no']} {sec['title']}", "topics": sec.get("topics_text", "")[:220]}
                        for sec in ch.get("sections", [])
                        if any(k in (sec["title"] + sec.get("topics_text", "")) for k in kws)
                    ] or [{"section": f"{sec['section_no']} {sec['title']}", "topics": sec.get("topics_text", "")[:140]} for sec in ch.get("sections", [])[:3]]
                    result["syllabus_matches"].append({
                        "subject": s["subject"],
                        "chapter": f"{ch['chapter_no']} {ch['title']}",
                        "part": ch.get("part"),
                        "score": score,
                        "basic_requirements": ch.get("basic_requirements", [])[:2],
                        "matched_sections": matched_secs[:5],
                    })
            for st in s.get("appendix_statutes", []):
                if any(k in (st["title"] + " " + st.get("meta", "")) for k in kws):
                    result["statute_matches"].append({"subject": s["subject"], "title": st["title"], "doc_number": st.get("doc_number")})

        result["syllabus_matches"].sort(key=lambda x: -x["score"])
        result["syllabus_matches"] = result["syllabus_matches"][:5]

    if dna_path.exists():
        dna = json.loads(dna_path.read_text(encoding="utf-8"))
        result["prep_book_errata_warnings"] = dna.get("prep_book_errata_warnings", [])
        for mod in dna.get("topic_modules", []):
            if nsub and nsub != mod["subject"]:
                continue
            blob = json.dumps(mod, ensure_ascii=False)
            score = sum(1 for k in kws if k in blob)
            if score > 0 or not kws:
                m_copy = dict(mod)
                m_copy["_score"] = score
                result["exam_dna_matches"].append(m_copy)
        result["exam_dna_matches"].sort(key=lambda x: -x["_score"])
        result["exam_dna_matches"] = result["exam_dna_matches"][:5]

    return result


def search_private_db(db_path: Path, keyword: str, subject: Optional[str], limit: int, course_only: bool = False) -> Dict[str, Any]:
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    kws = [k.strip() for k in keyword.replace("，", " ").replace(",", " ").split() if k.strip()]

    nsub = norm_subject(subject)
    # 1. Nine-volume TOC hits
    toc_hits = []
    if not course_only:
        toc_rows = cur.execute("SELECT subject, pdf_filename, pdf_offset, chapter_title, book_start_page, book_end_page FROM nine_vol_toc").fetchall()
        for r in toc_rows:
            if nsub and nsub != r[0]:
                continue
            if any(k in r[3] for k in kws) or not kws:
                toc_hits.append({
                    "subject": r[0],
                    "pdf_filename": r[1],
                    "chapter": r[3],
                    "book_pages": f"{r[4]}-{r[5]}",
                    "pdf_pages": f"{r[4] + r[2]}-{r[5] + r[2]}",
                })

    # 2. LIKE-based substring search (reliable for Chinese CJK without external tokenizer)
    where_clauses = []
    params: List[Any] = []
    if course_only:
        where_clauses.append("doc_group = 'course_material'")
    elif nsub:
        where_clauses.append("(subject = ? OR subject = 'civil_commercial' OR doc_group = 'course_material')")
        params.append(nsub)

    if kws:
        kw_sql = " OR ".join(["(title LIKE ? OR content LIKE ?)"] * len(kws))
        where_clauses.append(f"({kw_sql})")
        for k in kws:
            params.extend([f"%{k}%", f"%{k}%"])

    where_sql = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
    rows = cur.execute(
        f"SELECT doc_group, source_type, year, subject, title, page_ref, source_file, content FROM docs {where_sql} LIMIT 100",
        params,
    ).fetchall()

    scored_cases = []
    scored_past = []
    scored_course = []
    for r in rows:
        score = sum((r[4] + r[7]).count(k) for k in kws) if kws else 1
        item = {
            "source_type": r[1],
            "year": r[2],
            "subject": r[3],
            "title": r[4],
            "page_ref": r[5],
            "source_file": r[6],
            "score": score,
            "snippet": r[7][:360].replace("\n", " "),
        }
        if r[0] == "case_guide":
            scored_cases.append(item)
        elif r[0] == "course_material":
            scored_course.append(item)
        else:
            scored_past.append(item)

    scored_cases.sort(key=lambda x: -x["score"])
    scored_past.sort(key=lambda x: (-x["year"], -x["score"]))
    scored_course.sort(key=lambda x: -x["score"])
    conn.close()

    return {
        "private_index_active": True,
        "private_db": str(db_path),
        "course_material_hits": scored_course[:limit],
        "nine_vol_toc_hits": toc_hits[:6],
        "case_guide_hits": scored_cases[:limit],
        "past_exam_hits": scored_past[:limit],
    }


def slice_nine_vol(db_path: Path, chapter_kw: str, out_pdf: Path, max_pages: int = 8) -> int:
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        print("ERROR: pypdf is required for --slice-chapter", file=sys.stderr)
        return 1
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    row_dir = cur.execute("SELECT value FROM meta WHERE key='guides_dir'").fetchone()
    if not row_dir:
        print("ERROR: guides_dir not found in private index meta", file=sys.stderr)
        return 1
    guides_dir = Path(row_dir[0])
    hit = cur.execute(
        "SELECT pdf_filename, pdf_offset, chapter_title, book_start_page, book_end_page FROM nine_vol_toc WHERE chapter_title LIKE ? LIMIT 1",
        (f"%{chapter_kw}%",),
    ).fetchone()
    conn.close()
    if not hit:
        print(f"ERROR: No Nine-Volume chapter matching '{chapter_kw}'", file=sys.stderr)
        return 1
    pdf_matches = list(guides_dir.rglob(hit[0]))
    if not pdf_matches:
        print(f"ERROR: PDF not found: {hit[0]} under {guides_dir}", file=sys.stderr)
        return 1
    reader = PdfReader(str(pdf_matches[0]))
    writer = PdfWriter()
    s_pdf = hit[3] + hit[1]
    e_pdf = min(hit[4] + hit[1], s_pdf + max_pages - 1, len(reader.pages))
    for p in range(s_pdf, e_pdf + 1):
        writer.add_page(reader.pages[p - 1])
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with open(out_pdf, "wb") as f:
        writer.write(f)
    print(f"SLICED: {hit[2]} -> {out_pdf} (PDF p{s_pdf}-{e_pdf}, book p{s_pdf-hit[1]}-{e_pdf-hit[1]})")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Query built-in Civil/Commercial knowledge + optional local private index")
    parser.add_argument("--keyword", default="", help="Topic keywords (space-separated), e.g. '担保 追偿' or '减资 股东'")
    parser.add_argument("--subject", default=None, help="Filter subject: civil/民法 or commercial/商法")
    parser.add_argument("--limit", type=int, default=4, help="Max hits per private category")
    parser.add_argument("--private-index", default=None, help="Optional path to local private SQLite index")
    parser.add_argument("--course-only", action="store_true", help="Only return undergrad course materials from private index (skip bar exam guides)")
    parser.add_argument("--slice-chapter", default=None, help="Optional: slice scanned Nine-Volume chapter pages to a small PDF")
    parser.add_argument("--slice-out", default="nine_vol_slice.pdf", help="Output path when using --slice-chapter")
    parser.add_argument("--max-slice-pages", type=int, default=8)
    args = parser.parse_args()

    priv_db = find_private_db(args.private_index)

    if args.slice_chapter:
        if not priv_db:
            print("ERROR: --slice-chapter requires a local private index with your Nine-Volume PDFs.", file=sys.stderr)
            return 1
        return slice_nine_vol(priv_db, args.slice_chapter, Path(args.slice_out), args.max_slice_pages)

    output: Dict[str, Any] = {
        "mode": "course_private_only" if (args.course_only and priv_db) else ("builtin_plus_private" if priv_db else "builtin_open_source_only"),
        "query": {"keyword": args.keyword, "subject": args.subject, "course_only": args.course_only},
        "builtin_knowledge": {} if args.course_only else search_builtin_knowledge(args.keyword, args.subject),
    }
    if priv_db:
        output["private_corpus"] = search_private_db(priv_db, args.keyword, args.subject, args.limit, args.course_only)
    else:
        output["private_corpus"] = {
            "private_index_active": False,
            "note": "未检测到本地私有 PDF 索引，已平滑使用内置开源民商法知识骨架（2026大纲＋高频命题DNA），可开箱即用。"
        }

    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
