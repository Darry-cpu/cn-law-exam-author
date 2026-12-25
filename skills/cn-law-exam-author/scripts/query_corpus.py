#!/usr/bin/env python3
"""
Fast, Token-Lean Unified Corpus Retrieval Script for cn-law-exam-author (v1.0.1, Python stdlib only).
  - Selective pack loading: reads ONLY the matching subject pack(s) (~5x faster)
  - Token-lean default JSON output (~65% fewer LLM input tokens; pass --full for verbose output)
  - Automatically enriches with optional local private SQLite index if present
"""

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_exam import ensure_utf8_stdio

SKILL_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = SKILL_ROOT / "knowledge"

PACK_SUBJECTS: Dict[str, Set[str]] = {
    "civil_commercial": {"civil", "commercial", "ip", "economic", "environmental", "labor"},
    "criminal": {"criminal"},
    "criminal_procedure": {"criminal_procedure"},
    "administrative": {"administrative"},
    "civil_procedure": {"civil_procedure"},
    "theory": {"xi_thought", "jurisprudence", "constitutional", "legal_history", "judicial_ethics"},
    "international": {"intl_public", "intl_private", "intl_economic"},
}

SUBJECT_ALIASES: Dict[str, Set[str]] = {
    "civil": {"civil"}, "民法": {"civil"},
    "commercial": {"commercial"}, "商法": {"commercial"},
    "ip": {"ip"}, "知产": {"ip"}, "知识产权": {"ip"}, "知识产权法": {"ip"},
    "economic": {"economic"}, "经济": {"economic"}, "经济法": {"economic"},
    "environmental": {"environmental"}, "环境": {"environmental"}, "环境法": {"environmental"}, "环境资源法": {"environmental"},
    "labor": {"labor"}, "劳动": {"labor"}, "劳动法": {"labor"}, "劳动与社会保障法": {"labor"},
    "民商法": PACK_SUBJECTS["civil_commercial"], "广义民商法": PACK_SUBJECTS["civil_commercial"],
    "商经知": {"commercial", "ip", "economic", "environmental", "labor"},
    "criminal": {"criminal"}, "刑法": {"criminal"},
    "criminal_procedure": {"criminal_procedure"}, "刑诉": {"criminal_procedure"}, "刑事诉讼法": {"criminal_procedure"},
    "administrative": {"administrative"}, "行政": {"administrative"}, "行政法": {"administrative"}, "行政法与行政诉讼法": {"administrative"},
    "civil_procedure": {"civil_procedure"}, "民诉": {"civil_procedure"}, "民事诉讼法": {"civil_procedure"}, "民事诉讼法与仲裁制度": {"civil_procedure"}, "仲裁法": {"civil_procedure"},
    "xi_thought": {"xi_thought"}, "习法": {"xi_thought"}, "习近平法治思想": {"xi_thought"},
    "jurisprudence": {"jurisprudence"}, "法理": {"jurisprudence"}, "法理学": {"jurisprudence"},
    "constitutional": {"constitutional"}, "宪法": {"constitutional"},
    "legal_history": {"legal_history"}, "法史": {"legal_history"}, "法制史": {"legal_history"}, "中国法律史": {"legal_history"},
    "judicial_ethics": {"judicial_ethics"}, "司职": {"judicial_ethics"}, "职业道德": {"judicial_ethics"}, "司法制度和法律职业道德": {"judicial_ethics"},
    "theory": PACK_SUBJECTS["theory"], "理论法": PACK_SUBJECTS["theory"], "理论法学": PACK_SUBJECTS["theory"],
    "intl_public": {"intl_public"}, "国公": {"intl_public"}, "国际公法": {"intl_public"}, "国际法": {"intl_public"},
    "intl_private": {"intl_private"}, "国私": {"intl_private"}, "国际私法": {"intl_private"},
    "intl_economic": {"intl_economic"}, "国经": {"intl_economic"}, "国际经济法": {"intl_economic"},
    "international": PACK_SUBJECTS["international"], "三国法": PACK_SUBJECTS["international"],
    "卷一": PACK_SUBJECTS["theory"] | {"criminal", "criminal_procedure", "administrative", "intl_public"},
    "卷二": PACK_SUBJECTS["civil_commercial"] | {"civil_procedure", "intl_private", "intl_economic"},
}

PDF_FALLBACK_KEYWORDS = {
    "1法理学": ("法理学", "理论法", "宪法"),
    "2民法": ("民法",),
    "3刑法": ("刑法",),
    "4行政法": ("行政法",),
    "5民事诉讼法": ("民事诉讼法", "民诉"),
    "6刑事诉讼法": ("刑事诉讼法", "刑诉"),
    "7商法": ("商法",),
    "8知识产权法": ("知识产权法", "知产"),
    "9三国法": ("三国法", "国际法"),
}


def norm_subjects(s: Optional[str]) -> Optional[Set[str]]:
    if not s:
        return None
    raw = s.strip()
    if raw.lower() in SUBJECT_ALIASES:
        return SUBJECT_ALIASES[raw.lower()]
    if raw in SUBJECT_ALIASES:
        return SUBJECT_ALIASES[raw]
    parts = [p.strip() for p in raw.replace("，", ",").split(",") if p.strip()]
    out: Set[str] = set()
    for p in parts:
        out.update(SUBJECT_ALIASES.get(p.lower(), SUBJECT_ALIASES.get(p, {p})))
    return out or None


def target_packs(nsubs: Optional[Set[str]]) -> List[str]:
    if not nsubs:
        return list(PACK_SUBJECTS.keys())
    return [p for p, codes in PACK_SUBJECTS.items() if codes & nsubs]


def find_private_db(explicit: Optional[str]) -> Optional[Path]:
    if explicit:
        p = Path(explicit)
        return p if p.exists() else None
    env_p = os.environ.get("CN_LAW_PRIVATE_INDEX")
    if env_p and Path(env_p).exists():
        return Path(env_p)
    bases = [
        SKILL_ROOT.parent / "cn-law-exam-workspace" / "index",
        Path.home() / ".gemini" / "antigravity" / "scratch" / "cn-law-exam-workspace" / "index",
    ]
    for base in bases:
        for fname in ("full_18_subjects_private.sqlite", "bar_private.sqlite", "civil_commercial_private.sqlite"):
            c = base / fname
            if c.exists():
                return c
    return None


def search_builtin_knowledge(keyword: str, subject: Optional[str], full: bool = False) -> Dict[str, Any]:
    kws = [k.strip() for k in keyword.replace("，", " ").replace(",", " ").split() if k.strip()]
    nsubs = norm_subjects(subject)
    packs = target_packs(nsubs)

    syl_hits: List[Dict[str, Any]] = []
    stat_hits: List[Dict[str, Any]] = []
    dna_hits: List[Dict[str, Any]] = []
    errata: List[Dict[str, Any]] = []

    topic_cap = 220 if full else 120
    for pack in packs:
        syl_path = KNOWLEDGE_DIR / f"{pack}_syllabus_2026.json"
        if syl_path.exists():
            syl = json.loads(syl_path.read_text(encoding="utf-8"))
            for s in syl.get("subjects", []):
                if nsubs and s["subject_code"] not in nsubs:
                    continue
                for ch in s.get("chapters", []):
                    ch_blob = ch["title"] + " " + " ".join(
                        sec["title"] + " " + sec.get("topics_text", "") for sec in ch.get("sections", [])
                    )
                    score = sum(1 for k in kws if k in ch_blob)
                    if score > 0 or not kws:
                        matched_secs = [
                            {"section": f"{sec['section_no']} {sec['title']}", "topics": sec.get("topics_text", "")[:topic_cap]}
                            for sec in ch.get("sections", [])
                            if any(k in (sec["title"] + sec.get("topics_text", "")) for k in kws)
                        ] or [{"section": f"{sec['section_no']} {sec['title']}", "topics": sec.get("topics_text", "")[:80]} for sec in ch.get("sections", [])[:2]]
                        item: Dict[str, Any] = {
                            "subject": s["subject"],
                            "chapter": f"{ch['chapter_no']} {ch['title']}",
                            "score": score,
                            "sections": matched_secs[: (5 if full else 3)],
                        }
                        if full and ch.get("basic_requirements"):
                            item["basic_requirements"] = ch["basic_requirements"][:2]
                        syl_hits.append(item)
                if kws:
                    for st in s.get("appendix_statutes", []):
                        if any(k in (st["title"] + " " + (st.get("meta") or "")) for k in kws):
                            stat_hits.append({"subject": s["subject"], "title": st["title"], "doc_number": st.get("doc_number")})

        dna_path = KNOWLEDGE_DIR / f"{pack}_exam_dna.json"
        if dna_path.exists():
            dna = json.loads(dna_path.read_text(encoding="utf-8"))
            for w in dna.get("prep_book_errata_warnings", []):
                if full or not kws or any(k in json.dumps(w, ensure_ascii=False) for k in kws):
                    errata.append({"book": w.get("book"), "rule": w.get("authoritative_rule")})
            for mod in dna.get("topic_modules", []):
                if nsubs and mod.get("subject") not in nsubs:
                    continue
                blob = json.dumps(mod, ensure_ascii=False)
                score = sum(1 for k in kws if k in blob)
                if score > 0 or not kws:
                    m_out = dict(mod) if full else {
                        "topic_id": mod["topic_id"],
                        "name": mod["name"],
                        "hot_2026": mod.get("hot_2026", False),
                        "core_statutes": mod.get("core_statutes", []),
                        "classic_traps": mod.get("classic_traps", []),
                        "fact_variable_switches": mod.get("fact_variable_switches", []),
                        "controversy_guidance": mod.get("controversy_guidance", ""),
                    }
                    m_out["_score"] = score
                    dna_hits.append(m_out)

    syl_hits.sort(key=lambda x: -x["score"])
    dna_hits.sort(key=lambda x: -x["_score"])
    out: Dict[str, Any] = {
        "syllabus_matches": syl_hits[: (8 if full else 3)],
        "exam_dna_matches": dna_hits[: (6 if full else 3)],
    }
    if stat_hits:
        out["statute_matches"] = stat_hits[: (12 if full else 6)]
    if errata:
        out["errata_warnings"] = errata[: (8 if full else 3)]
    return out


def search_private_db(db_path: Path, keyword: str, subject: Optional[str], limit: int, course_only: bool = False, full: bool = False) -> Dict[str, Any]:
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    kws = [k.strip() for k in keyword.replace("，", " ").replace(",", " ").split() if k.strip()]
    nsubs = norm_subjects(subject)

    toc_hits = []
    if not course_only:
        for r in cur.execute("SELECT subject, pdf_filename, pdf_offset, chapter_title, book_start_page, book_end_page FROM nine_vol_toc"):
            if nsubs and r[0] not in nsubs:
                continue
            if any(k in r[3] for k in kws) or not kws:
                toc_hits.append({"subject": r[0], "chapter": r[3], "pdf_pages": f"{r[4]+r[2]}-{r[5]+r[2]}"})

    where_clauses: List[str] = []
    params: List[Any] = []
    if course_only:
        where_clauses.append("doc_group = 'course_material'")
    elif nsubs:
        placeholders = ",".join("?" for _ in nsubs)
        where_clauses.append(f"(subject IN ({placeholders}) OR subject IN ('civil_commercial','all') OR doc_group = 'course_material')")
        params.extend(sorted(nsubs))

    if kws:
        where_clauses.append("(" + " OR ".join(["(title LIKE ? OR content LIKE ?)"] * len(kws)) + ")")
        for k in kws:
            params.extend([f"%{k}%", f"%{k}%"])

    where_sql = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
    rows = cur.execute(
        f"SELECT doc_group, source_type, year, subject, title, page_ref, source_file, content "
        f"FROM docs {where_sql} ORDER BY year DESC, id DESC LIMIT 250",
        params,
    ).fetchall()
    conn.close()

    snip_len = 360 if full else 160
    scored: Dict[str, List[Dict[str, Any]]] = {"case_guide": [], "past_exam": [], "course_material": []}
    for r in rows:
        score = sum((r[4] + r[7]).count(k) for k in kws) if kws else 1
        bucket = r[0] if r[0] in scored else "past_exam"
        scored[bucket].append({
            "source_type": r[1],
            "year": r[2],
            "subject": r[3],
            "title": r[4],
            "page_ref": r[5],
            "score": score,
            "snippet": r[7][:snip_len].replace("\n", " "),
        })

    scored["case_guide"].sort(key=lambda x: -x["score"])
    scored["past_exam"].sort(key=lambda x: (-x["year"], -x["score"]))
    scored["course_material"].sort(key=lambda x: -x["score"])

    res: Dict[str, Any] = {"private_index_active": True}
    if scored["course_material"]:
        res["course_material_hits"] = scored["course_material"][:limit]
    if toc_hits:
        res["nine_vol_toc_hits"] = toc_hits[: (6 if full else 4)]
    if scored["case_guide"]:
        res["case_guide_hits"] = scored["case_guide"][:limit]
    if scored["past_exam"]:
        res["past_exam_hits"] = scored["past_exam"][:limit]
    return res


def _resolve_local_pdf(guides_dir: Path, expected_name: str) -> Optional[Path]:
    direct = list(guides_dir.rglob(expected_name))
    if direct:
        return direct[0]
    for prefix, kws in PDF_FALLBACK_KEYWORDS.items():
        if expected_name.startswith(prefix):
            for p in guides_dir.rglob("*.pdf"):
                if any(k in p.name for k in kws) and "案例" not in p.name and "大纲" not in p.name:
                    return p
    return None


def slice_nine_vol(db_path: Path, chapter_kw: str, out_pdf: Path, max_pages: int = 8) -> int:
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        print("ERROR: pypdf is required for --slice-chapter", file=sys.stderr)
        return 1
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    row_dir = cur.execute("SELECT value FROM meta WHERE key='guides_dir'").fetchone()
    hit = cur.execute(
        "SELECT pdf_filename, pdf_offset, chapter_title, book_start_page, book_end_page FROM nine_vol_toc WHERE chapter_title LIKE ? LIMIT 1",
        (f"%{chapter_kw}%",),
    ).fetchone()
    conn.close()
    if not row_dir or not hit:
        print(f"ERROR: No Nine-Volume chapter matching '{chapter_kw}'", file=sys.stderr)
        return 1
    pdf_path = _resolve_local_pdf(Path(row_dir[0]), hit[0])
    if not pdf_path:
        print(f"ERROR: PDF not found for {hit[0]} under {row_dir[0]}", file=sys.stderr)
        return 1
    reader = PdfReader(str(pdf_path))
    writer = PdfWriter()
    s_pdf = hit[3] + hit[1]
    e_pdf = min(hit[4] + hit[1], s_pdf + max_pages - 1, len(reader.pages))
    for p in range(s_pdf, e_pdf + 1):
        writer.add_page(reader.pages[p - 1])
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with open(out_pdf, "wb") as f:
        writer.write(f)
    print(f"SLICED: {hit[2]} -> {out_pdf} (PDF p{s_pdf}-{e_pdf})")
    return 0


def main() -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Fast token-lean corpus search across all 18 subjects (v1.0.1)")
    parser.add_argument("--keyword", default="", help="Space-separated topic keywords")
    parser.add_argument("--subject", default=None, help="Any of 18 subjects or cluster (刑法/民法/理论法/三国法/卷一/卷二)")
    parser.add_argument("--limit", type=int, default=3, help="Max private hits per category (default 3 for low tokens)")
    parser.add_argument("--private-index", default=None, help="Optional path to local private SQLite index")
    parser.add_argument("--course-only", action="store_true", help="Only return undergrad course materials")
    parser.add_argument("--full", action="store_true", help="Return verbose full JSON output")
    parser.add_argument("--slice-chapter", default=None, help="Slice scanned Nine-Volume chapter pages to a small PDF")
    parser.add_argument("--slice-out", default="nine_vol_slice.pdf")
    parser.add_argument("--max-slice-pages", type=int, default=8)
    args = parser.parse_args()

    priv_db = find_private_db(args.private_index)
    if args.slice_chapter:
        if not priv_db:
            print("ERROR: --slice-chapter requires a local private index.", file=sys.stderr)
            return 1
        return slice_nine_vol(priv_db, args.slice_chapter, Path(args.slice_out), args.max_slice_pages)

    output: Dict[str, Any] = {
        "mode": "course_private_only" if (args.course_only and priv_db) else ("builtin_plus_private" if priv_db else "builtin_open_source_only"),
        "builtin_knowledge": {} if args.course_only else search_builtin_knowledge(args.keyword, args.subject, full=args.full),
    }
    if priv_db:
        output["private_corpus"] = search_private_db(priv_db, args.keyword, args.subject, args.limit, args.course_only, full=args.full)

    if args.full:
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(output, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
