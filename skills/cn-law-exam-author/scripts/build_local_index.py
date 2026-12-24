#!/usr/bin/env python3
"""
Build an optional LOCAL private SQLite FTS5 index from user-owned PDFs
(2026 Case Analysis Guide Vol.2 + 2014-2025 Past Exams + Nine-Volume Civil/Commercial TOC map).

IMPORTANT: The generated .sqlite file MUST stay in your local workspace (NEVER commit copyrighted
book text or past exam PDFs to public GitHub repos).
"""

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import List, Tuple

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    from docx import Document as DocxDocument
except ImportError:
    DocxDocument = None


# Verified 2026 Nine-Volume Civil (offset +14) & Commercial (offset +12) chapter page maps
NINE_VOL_TOC = [
    # 2民法-26九大本 (PDF p15 = book p001, offset = +14)
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第一章 民法概述", 3, 40),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第二章 自然人", 41, 61),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第三章 法人和非法人组织", 62, 86),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第四章 民事法律行为", 87, 115),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第五章 代理", 116, 124),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第六章 诉讼时效与期间 + 总则编重难点辨析", 125, 136),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第七章 物权概述", 139, 153),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第八章 所有权", 154, 175),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第九章 用益物权", 176, 188),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第十章 担保物权", 189, 244),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第十一章 占有 + 物权编重难点辨析", 245, 253),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第十二章 债与合同概述", 260, 278),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第十三章 合同的订立和效力", 279, 299),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第十四章 合同的履行", 300, 316),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第十五章 合同的保全和债的担保", 317, 327),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第十六章 合同的变更、转让和权利义务终止", 328, 354),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第十七章 违约责任", 355, 369),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第十八章 转移财产权利合同（买卖/赠与/借款/租赁/融资租赁）", 370, 389),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第十九章 完成工作交付成果合同（承揽/建设工程）", 390, 398),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第二十章 提供劳务合同（保理/运输/委托等）", 399, 416),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第二十一章 技术合同★（2026新增/重大调整）", 417, 422),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第二十二章 保证合同、合伙合同", 423, 428),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第二十三章 准合同 + 合同编重难点辨析", 429, 447),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第四编 人格权（第二十四至二十五章）", 448, 493),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第五编 婚姻家庭（第二十六至二十九章）", 494, 564),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第六编 继承（第三十至三十三章）", 565, 596),
    ("civil", "2民法-26九大本_compressed.pdf", 14, "第七编 侵权责任（第三十四至三十五章）", 597, 694),
    # 7商法-26九大本 (PDF p13 = book p001, offset = +12)
    ("commercial", "7商法-26九大本_compressed.pdf", 12, "第一章 公司法（总则/设立/股权转让/治理/增减资/解散清算+辨析）", 1, 77),
    ("commercial", "7商法-26九大本_compressed.pdf", 12, "第二章 合伙企业法", 78, 95),
    ("commercial", "7商法-26九大本_compressed.pdf", 12, "第三章 个人独资企业法", 96, 102),
    ("commercial", "7商法-26九大本_compressed.pdf", 12, "第四章 外商投资法", 103, 111),
    ("commercial", "7商法-26九大本_compressed.pdf", 12, "第五章 企业破产法", 112, 155),
    ("commercial", "7商法-26九大本_compressed.pdf", 12, "第六章 票据法", 156, 179),
    ("commercial", "7商法-26九大本_compressed.pdf", 12, "第七章 证券法", 180, 225),
    ("commercial", "7商法-26九大本_compressed.pdf", 12, "第八章 保险法", 226, 254),
    ("commercial", "7商法-26九大本_compressed.pdf", 12, "第九章 海商法★（2025-10-28新修订重点）", 255, 280),
    ("commercial", "7商法-26九大本_compressed.pdf", 12, "第十章 信托法", 281, 294),
    # 8知识产权法-26九大本 (含知产/经济/环资/劳动，PDF p13 = book p001, offset = +12)
    ("ip", "8知识产权法-26九大本_compressed.pdf", 12, "知识产权法·第一章 知识产权保护概述", 1, 4),
    ("ip", "8知识产权法-26九大本_compressed.pdf", 12, "知识产权法·第二章 著作权", 5, 17),
    ("ip", "8知识产权法-26九大本_compressed.pdf", 12, "知识产权法·第三章 专利权", 18, 30),
    ("ip", "8知识产权法-26九大本_compressed.pdf", 12, "知识产权法·第四章 商标权 + 本学科重难点辨析", 31, 45),
    ("economic", "8知识产权法-26九大本_compressed.pdf", 12, "经济法·第一章 竞争法★（反垄断法/反不正当竞争法2025修订）", 46, 67),
    ("economic", "8知识产权法-26九大本_compressed.pdf", 12, "经济法·第二章 消费者法（消法/产品质量法/食品安全法）", 68, 98),
    ("economic", "8知识产权法-26九大本_compressed.pdf", 12, "经济法·第三章 银行业法", 99, 113),
    ("economic", "8知识产权法-26九大本_compressed.pdf", 12, "经济法·第四章 财税法（税法/审计法）", 114, 138),
    ("economic", "8知识产权法-26九大本_compressed.pdf", 12, "经济法·第五章 土地法和房地产法", 139, 163),
    ("environmental", "8知识产权法-26九大本_compressed.pdf", 12, "环境资源法·第一章 生态环境保护法★", 164, 203),
    ("environmental", "8知识产权法-26九大本_compressed.pdf", 12, "环境资源法·第二章 自然资源法（含生态保护★/森林/矿产）", 204, 227),
    ("labor", "8知识产权法-26九大本_compressed.pdf", 12, "劳动与社会保障法·第一章 劳动法（劳动合同/基准/争议）", 228, 253),
    ("labor", "8知识产权法-26九大本_compressed.pdf", 12, "劳动与社会保障法·第二章 社会保障法（社会保险法）", 254, 267),
]

CIVIL_COMM_KEYWORDS = (
    "民法", "合同", "担保", "抵押", "质押", "留置", "保证", "物权", "善意取得", "无权处分",
    "公司", "股东", "股权", "减资", "出资", "董事", "合伙", "破产", "票据", "汇票", "保险",
    "信托", "海商", "侵权", "婚姻", "继承", "定金", "违约", "代位权", "撤销权", "租赁", "买卖",
    "著作权", "专利", "商标", "商业秘密", "反垄断", "不正当竞争", "消费者", "食品安全", "土地管理", "税收",
    "环境", "排污", "生态", "自然资源", "劳动合同", "试用期", "竞业限制", "劳务派遣", "工伤", "社会保险", "经济补偿",
)


def init_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE nine_vol_toc (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT,
            pdf_filename TEXT,
            pdf_offset INTEGER,
            chapter_title TEXT,
            book_start_page INTEGER,
            book_end_page INTEGER
        );
        CREATE TABLE docs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doc_group TEXT,       -- case_guide | past_exam
            source_type TEXT,     -- prep_case_guide | official_past_exam | recalled_past_exam
            year INTEGER,
            subject TEXT,         -- civil | commercial | civil_commercial
            title TEXT,
            page_ref TEXT,
            source_file TEXT,
            content TEXT
        );
        CREATE VIRTUAL TABLE docs_fts USING fts5(
            title, content, content='docs', content_rowid='id', tokenize='unicode61'
        );
        """
    )
    conn.commit()
    return conn


def index_case_guide_vol2(conn: sqlite3.Connection, guides_dir: Path) -> int:
    if PdfReader is None:
        print("  [SKIP] 未安装 pypdf，跳过 PDF 案例书建库")
        return 0
    candidates = list(guides_dir.rglob("*案例分析指导用书下册*.pdf"))
    if not candidates:
        print("  [SKIP] 未找到 2026 案例分析指导用书下册 PDF")
        return 0
    pdf_path = candidates[0]
    reader = PdfReader(str(pdf_path))
    cur = conn.cursor()
    count = 0
    # Group every 4 pages as an indexed section chunk (civil: PDF p13-174; commercial: p175-256; advanced: p336-424)
    ranges = [
        ("civil", 13, 174),
        ("commercial", 175, 256),
        ("civil_commercial", 336, len(reader.pages)),
    ]
    for subj, s_p, e_p in ranges:
        e_p = min(e_p, len(reader.pages))
        for start in range(s_p, e_p + 1, 4):
            end = min(start + 3, e_p)
            texts = []
            for p in range(start, end + 1):
                t = (reader.pages[p - 1].extract_text() or "").strip()
                if t:
                    texts.append(t)
            joined = "\n".join(texts)
            if len(joined) < 80:
                continue
            first_line = next((ln.strip() for ln in joined.splitlines() if len(ln.strip()) >= 4), f"案例下册P{start}-{end}")
            cur.execute(
                "INSERT INTO docs (doc_group, source_type, year, subject, title, page_ref, source_file, content) VALUES (?,?,?,?,?,?,?,?)",
                ("case_guide", "prep_case_guide", 2026, subj, first_line[:80], f"PDF p{start}-{end} (书内约p{start-12}-{end-12})", pdf_path.name, joined),
            )
            count += 1
    conn.commit()
    print(f"  [OK] 2026 案例分析指导用书下册（民商法）入库 {count} 个切片")
    return count


def index_past_exams(conn: sqlite3.Connection, past_dir: Path) -> int:
    if PdfReader is None or not past_dir.exists():
        print("  [SKIP] 未找到历年真题目录或未安装 pypdf")
        return 0
    cur = conn.cursor()
    count = 0
    for pdf_path in sorted(past_dir.glob("*.pdf")):
        name = pdf_path.name
        if "答案" in name or "解析" in name:
            # Index question stems primarily (avoid bloating with institution commentary as law)
            if "主观题及答案" not in name:
                continue
        m_yr = re.search(r"(20\d{2})", name)
        year = int(m_yr.group(1)) if m_yr else 0
        source_type = "official_past_exam" if (year and year <= 2017) else "recalled_past_exam"
        try:
            reader = PdfReader(str(pdf_path))
        except Exception:
            continue
        for idx, pg in enumerate(reader.pages, 1):
            txt = (pg.extract_text() or "").strip()
            if len(txt) < 120:
                continue
            # Filter to Civil & Commercial relevant pages
            hits = sum(1 for kw in CIVIL_COMM_KEYWORDS if kw in txt)
            if hits < 2:
                continue
            if sum(txt.count(k) for k in ("劳动合同", "试用期", "工伤", "竞业限制", "劳务派遣", "社会保险")) >= 2:
                subj = "labor"
            elif sum(txt.count(k) for k in ("环境", "排污", "生态", "矿产", "森林")) >= 2:
                subj = "environmental"
            elif sum(txt.count(k) for k in ("反垄断", "不正当竞争", "消费者", "食品安全", "税法", "个人所得税", "土地管理")) >= 2:
                subj = "economic"
            elif sum(txt.count(k) for k in ("著作权", "专利", "商标", "商业秘密")) >= 2:
                subj = "ip"
            elif sum(txt.count(k) for k in ("公司", "股东", "破产", "票据", "合伙", "保险", "海商", "信托")) > sum(txt.count(k) for k in ("民法", "合同", "担保", "抵押", "物权", "侵权")):
                subj = "commercial"
            else:
                subj = "civil"
            cur.execute(
                "INSERT INTO docs (doc_group, source_type, year, subject, title, page_ref, source_file, content) VALUES (?,?,?,?,?,?,?,?)",
                ("past_exam", source_type, year, subj, f"{year}年真题样页（{name}）", f"p{idx}", name, txt),
            )
            count += 1
    conn.commit()
    print(f"  [OK] 2014–2025 历年民商法真题/回忆版入库 {count} 页")
    return count


def classify_course_file(name: str) -> str:
    low = name.lower()
    if any(k in low for k in ("大纲", "syllabus", "教学计划", "考核")):
        return "course_syllabus"
    if any(k in low for k in ("课件", "讲义", "笔记", "ppt", "slide", "lecture")):
        return "lecture_slides"
    if any(k in low for k in ("期末", "试卷", "试题", "真题", "exam", "test", "quiz")):
        return "past_course_exam"
    return "textbook_chapter"


def index_course_materials(conn: sqlite3.Connection, course_dir: Path, course_name: str) -> int:
    if not course_dir.exists():
        print(f"  [SKIP] 未找到本科课程资料目录: {course_dir}")
        return 0
    cur = conn.cursor()
    count = 0
    for fpath in sorted(course_dir.rglob("*")):
        if not fpath.is_file():
            continue
        ext = fpath.suffix.lower()
        stype = classify_course_file(fpath.name)
        chunks: List[Tuple[str, str]] = []
        if ext in (".md", ".txt"):
            txt = fpath.read_text(encoding="utf-8", errors="ignore").strip()
            for i in range(0, len(txt), 1800):
                part = txt[i : i + 1800].strip()
                if len(part) >= 50:
                    chunks.append((f"chunk {i // 1800 + 1}", part))
        elif ext == ".docx" and DocxDocument is not None:
            doc = DocxDocument(str(fpath))
            full = "\n".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
            for i in range(0, len(full), 1800):
                part = full[i : i + 1800].strip()
                if len(part) >= 50:
                    chunks.append((f"section {i // 1800 + 1}", part))
        elif ext == ".pdf" and PdfReader is not None:
            try:
                reader = PdfReader(str(fpath))
                for start in range(1, len(reader.pages) + 1, 3):
                    end = min(start + 2, len(reader.pages))
                    txt = "\n".join((reader.pages[p - 1].extract_text() or "").strip() for p in range(start, end + 1)).strip()
                    if len(txt) >= 50:
                        chunks.append((f"p{start}-{end}", txt))
            except Exception:
                continue
        for pref, content in chunks:
            cur.execute(
                "INSERT INTO docs (doc_group, source_type, year, subject, title, page_ref, source_file, content) VALUES (?,?,?,?,?,?,?,?)",
                ("course_material", stype, 2026, course_name, f"{course_name}｜{fpath.stem}", pref, fpath.name, content),
            )
            count += 1
    conn.commit()
    print(f"  [OK] 本科课程资料（{course_name}）入库 {count} 个切片（支持 PDF/DOCX/MD/TXT）")
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description="Build local private SQLite FTS5 index (Bar Exam &/or Undergraduate Course)")
    parser.add_argument("--guides-dir", default=None, help="Optional: directory containing 2026 official guide PDFs")
    parser.add_argument("--past-exams-dir", default=None, help="Optional: directory containing deduplicated past exam PDFs")
    parser.add_argument("--course-dir", default=None, help="Optional: directory containing undergrad course syllabus/slides/textbook/past exams (PDF/DOCX/MD/TXT)")
    parser.add_argument("--course-name", default="undergrad_course", help="Course label when indexing --course-dir")
    parser.add_argument("--out-db", required=True, help="Output SQLite file path (keep outside GitHub repo!)")
    args = parser.parse_args()

    if not any([args.guides_dir, args.past_exams_dir, args.course_dir]):
        print("ERROR: 请至少指定 --guides-dir、--past-exams-dir 或 --course-dir 之一", file=sys.stderr)
        return 1

    out_db = Path(args.out_db)
    conn = init_db(out_db)
    cur = conn.cursor()

    c1 = c2 = c3 = 0
    if args.guides_dir:
        cur.execute("INSERT INTO meta VALUES (?, ?)", ("guides_dir", str(Path(args.guides_dir).resolve())))
        cur.executemany(
            "INSERT INTO nine_vol_toc (subject, pdf_filename, pdf_offset, chapter_title, book_start_page, book_end_page) VALUES (?,?,?,?,?,?)",
            NINE_VOL_TOC,
        )
        conn.commit()
        print(f"  [OK] 九大本（广义民商法6科）章节页码映射表入库 {len(NINE_VOL_TOC)} 章")
        c1 = index_case_guide_vol2(conn, Path(args.guides_dir))

    if args.past_exams_dir:
        c2 = index_past_exams(conn, Path(args.past_exams_dir))

    if args.course_dir:
        cur.execute("INSERT INTO meta VALUES (?, ?)", ("course_name", args.course_name))
        c3 = index_course_materials(conn, Path(args.course_dir), args.course_name)

    cur.execute("INSERT INTO docs_fts(rowid, title, content) SELECT id, title, content FROM docs")
    conn.commit()
    conn.close()

    size_mb = out_db.stat().st_size / (1024 * 1024)
    print(f"\nDONE: Built private index {out_db} ({size_mb:.2f} MB) | case_guide={c1}, past_exam_pages={c2}, course_chunks={c3}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
