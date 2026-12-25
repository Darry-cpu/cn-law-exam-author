#!/usr/bin/env python3
"""
Zero-friction environment self-check (doctor) for cn-law-exam-author v1.0.1.
Verifies Python, optional deps, schemas, whitelist, exam_kit, and all 7 open-source knowledge packs (18 subjects).
"""

import json
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = SKILL_ROOT / "knowledge"
sys.path.insert(0, str(SKILL_ROOT / "scripts"))
from validate_exam import ensure_utf8_stdio

EXPECTED_PACKS = [
    "civil_commercial", "criminal", "criminal_procedure",
    "administrative", "civil_procedure", "theory", "international",
]
REQUIRED_JSON_ASSETS = [
    "schema/blueprint.schema.json",
    "schema/evidence.schema.json",
    "schema/material.schema.json",
    "schema/question.schema.json",
    "templates/export-whitelist.json",
]


def check_mod(name: str) -> bool:
    try:
        __import__(name)
        return True
    except Exception:
        return False


def main() -> int:
    ensure_utf8_stdio()
    print("=== cn-law-exam-author v1.0.1 全科目环境自检 (Doctor) ===\n")
    ok = True

    py_ver = sys.version_info
    py_ok = (py_ver.major, py_ver.minor) >= (3, 9)
    print(f"[{'PASS' if py_ok else 'FAIL'}] Python 版本: {py_ver.major}.{py_ver.minor}.{py_ver.micro} (需要 >= 3.9)")
    ok = ok and py_ok

    docx_ok = check_mod("docx")
    print(f"[{'PASS' if docx_ok else 'WARN'}] python-docx (导出 Word 试卷必需): {'已安装' if docx_ok else '未安装 -> pip install python-docx'}")

    pypdf_ok = check_mod("pypdf")
    print(f"[{'PASS' if pypdf_ok else 'INFO'}] pypdf (仅导入本地私有 PDF 需要): {'已安装' if pypdf_ok else '未安装 (开箱即用无需安装)'}")

    # Verify schemas, whitelist & exam_kit
    bad_assets = []
    for rel in REQUIRED_JSON_ASSETS:
        p = SKILL_ROOT / rel
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            bad_assets.append(rel)
    kit_ok = (SKILL_ROOT / "scripts" / "exam_kit.py").exists()
    core_ok = (not bad_assets) and kit_ok
    print(f"[{'PASS' if core_ok else 'FAIL'}] 核心配置与弱模型防呆工具 (schema/whitelist/exam_kit): {'完整就绪' if core_ok else f'异常: {bad_assets}'}")
    ok = ok and core_ok

    missing_packs = []
    total_subjects = total_chapters = total_statutes = total_modules = total_errata = 0
    pack_lines = []
    for pack in EXPECTED_PACKS:
        syl = KNOWLEDGE_DIR / f"{pack}_syllabus_2026.json"
        dna = KNOWLEDGE_DIR / f"{pack}_exam_dna.json"
        if not syl.exists() or not dna.exists():
            missing_packs.append(pack)
            continue
        sdata = json.loads(syl.read_text(encoding="utf-8"))
        ddata = json.loads(dna.read_text(encoding="utf-8"))
        s_list = sdata.get("subjects", [])
        total_subjects += len(s_list)
        total_chapters += sum(s.get("chapter_count", 0) for s in s_list)
        total_statutes += sum(s.get("statute_count", 0) for s in s_list)
        total_modules += len(ddata.get("topic_modules", []))
        total_errata += len(ddata.get("prep_book_errata_warnings", []))
        subj_summary = ", ".join(f"{s['subject']}({s['chapter_count']}章/{s['statute_count']}法规)" for s in s_list)
        pack_lines.append(f"       -> [{pack}] {subj_summary} | DNA={len(ddata.get('topic_modules', []))}")

    kb_ok = (not missing_packs) and total_subjects == 18
    print(f"[{'PASS' if kb_ok else 'FAIL'}] 内置全科目开源知识骨架 (knowledge/): {'7大知识包/全18科完整就绪' if kb_ok else f'缺失: {missing_packs}'}")
    ok = ok and kb_ok
    if kb_ok:
        for ln in pack_lines:
            print(ln)
        print(f"       -> 总计: 18门官方科目 / {total_chapters}章 / {total_statutes}部2026大纲法规 / {total_modules}个命题DNA模块 / {total_errata}条勘误与新法警示")

    from query_corpus import find_private_db
    priv = find_private_db(None)
    if priv:
        print(f"[PASS] 本地私有增强索引: 已就绪 ({priv}, {priv.stat().st_size / (1024*1024):.2f} MB)")
    else:
        print("[INFO] 本地私有增强索引: 未配置（开箱即用零影响；可选运行 scripts/build_local_index.py 启用增强检索）")

    print("\n=== 首次使用提示：两种可选进阶方案（开箱即用之外） ===")
    print("  [进阶方案 A｜法考增强私库] 挂载本地全套 9 册指导书 / 案例指导用书上下册 / 历年真题 PDF：")
    print("      python scripts/build_local_index.py --guides-dir <指导书目录> --past-exams-dir <真题目录> --out-db <工作区>/index/full_18_subjects_private.sqlite")
    print("  [进阶方案 B｜法学本科个性化私库] 挂载本校教学大纲 / 教师课件(PDF/DOCX/MD/TXT) / 往届期末卷：")
    print("      python scripts/build_local_index.py --course-dir <课程资料目录> --course-name \"<课程名>\" --out-db <工作区>/index/course_private.sqlite")

    print(f"\n体检结论: {'READY（全18科可立即出题）' if ok else 'NEEDS FIX（请先修复上述 FAIL 项）'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
