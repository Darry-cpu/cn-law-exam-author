#!/usr/bin/env python3
"""
Zero-friction environment self-check (doctor) for GitHub beginners using cn-law-exam-author.
"""

import json
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent


def check_mod(name: str) -> bool:
    try:
        __import__(name)
        return True
    except Exception:
        return False


def main() -> int:
    print("=== cn-law-exam-author 环境自检 (Doctor) ===\n")
    ok = True

    py_ver = sys.version_info
    py_ok = (py_ver.major, py_ver.minor) >= (3, 9)
    print(f"[{'PASS' if py_ok else 'FAIL'}] Python 版本: {py_ver.major}.{py_ver.minor}.{py_ver.micro} (需要 >= 3.9)")
    ok = ok and py_ok

    docx_ok = check_mod("docx")
    print(f"[{'PASS' if docx_ok else 'WARN'}] python-docx (导出 Word 试卷必需): {'已安装' if docx_ok else '未安装 -> 请运行: pip install python-docx'}")

    pypdf_ok = check_mod("pypdf")
    print(f"[{'PASS' if pypdf_ok else 'INFO'}] pypdf (仅在导入本地私有 PDF 时需要): {'已安装' if pypdf_ok else '未安装 (开箱即用内置知识库无需安装)'}")

    syl = SKILL_ROOT / "knowledge" / "civil_commercial_syllabus_2026.json"
    dna = SKILL_ROOT / "knowledge" / "civil_commercial_exam_dna.json"
    kb_ok = syl.exists() and dna.exists()
    print(f"[{'PASS' if kb_ok else 'FAIL'}] 内置民商法开源知识骨架 (knowledge/): {'完整就绪' if kb_ok else '缺失'}")
    ok = ok and kb_ok

    if kb_ok:
        sdata = json.loads(syl.read_text(encoding="utf-8"))
        ddata = json.loads(dna.read_text(encoding="utf-8"))
        subj_summary = ", ".join(f"{s['subject']}({s['chapter_count']}章/{s['statute_count']}法规)" for s in sdata["subjects"])
        print(f"       -> 2026大纲骨架: {subj_summary}")
        print(f"       -> 命题DNA模块: {len(ddata['topic_modules'])} 个核心模块, {len(ddata['prep_book_errata_warnings'])} 条辅导书勘误警示")

    # Check optional private index
    sys.path.insert(0, str(SKILL_ROOT / "scripts"))
    from query_corpus import find_private_db
    priv = find_private_db(None)
    if priv:
        print(f"[PASS] 本地私有增强索引: 已就绪 ({priv}, {priv.stat().st_size / (1024*1024):.2f} MB)")
    else:
        print("[INFO] 本地私有增强索引: 未配置（不影响开箱即用；如自备指导书/真题PDF，可运行 scripts/build_local_index.py 启用增强检索）")

    print("\n--- 法源与真实案例核验通道建议 ---")
    print("  1. 推荐（最轻便全面）：接入北大法宝 MCP (pkulaw-search) -> 逐字法条 + 历史沿革 + 百万真实司法案例")
    print("  2. 免费离线替代：接入开源 china-law-search (flk.npc.gov.cn 离线 SQLite MCP) -> 零成本逐字法条核验")
    print("  3. 人工/网页补证：从 flk.npc.gov.cn / court.gov.cn 查证逐字原文填入 verified_evidence_store.json")

    print("\n=== 首次使用提示：两种可选进阶方案（开箱即用之外） ===")
    print("  当前内置 2026 广义民商法 6 科知识骨架，零配置即可直接出题；如需进一步个性化，可二选一（或同时启用）：")
    print("  [进阶方案 A｜法考增强私库] 挂载你本地的法考指导书 / 历年真题 PDF（解锁案例结构、九大本切片与真题查重）：")
    print("      python scripts/build_local_index.py --guides-dir <指导书目录> --past-exams-dir <真题目录> --out-db <工作区>/index/bar_private.sqlite")
    print("  [进阶方案 B｜法学本科个性化私库] 挂载本校教学大纲 / 教师课件(PDF/DOCX/MD/TXT) / 往届期末卷（锁课堂重点与学派立场）：")
    print("      python scripts/build_local_index.py --course-dir <课程资料目录> --course-name \"<课程名>\" --out-db <工作区>/index/course_private.sqlite")

    print(f"\n体检结论: {'READY（可立即出题）' if ok else 'NEEDS FIX（请先修复上述 FAIL 项）'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
