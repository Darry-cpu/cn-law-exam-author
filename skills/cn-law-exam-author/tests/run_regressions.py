#!/usr/bin/env python3
"""
Regression test suite for cn-law-exam-author (covers all v0.4 mandatory regressions + Art. 13 Guarantee counterexample).
"""

import copy
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from validate_exam import validate_batch, compute_fact_hash, check_formal_readiness
from export_docx import export_student_docx, export_teacher_docx, export_audit_docx, assert_student_docx_clean
from docx import Document
import json
import subprocess


def base_fixtures():
    materials = [
        {
            "material_id": "MAT_SYL_2026",
            "source_type": "syllabus",
            "usage": "scope_lock",
            "title": "2026年法考大纲",
            "material_year": 2026,
            "verification_status": "verified",
            "permissions": {"allow_tagging": True, "allow_external_model": True, "allow_citation": True, "allow_distribution": False},
        },
        {
            "material_id": "MAT_PREP_CIVIL_2026",
            "source_type": "prep_core",
            "usage": "knowledge_structure",
            "title": "2026民法九大本",
            "material_year": 2026,
            "verification_status": "verified",
            "permissions": {"allow_tagging": True, "allow_external_model": True, "allow_citation": True, "allow_distribution": False},
        },
        {
            "material_id": "MAT_CASE_VOL2_2026",
            "source_type": "prep_case_guide",
            "usage": "case_design",
            "title": "2026案例分析指导用书下册",
            "material_year": 2026,
            "verification_status": "verified",
            "permissions": {"allow_tagging": True, "allow_external_model": True, "allow_citation": True, "allow_distribution": False},
        },
        {
            "material_id": "MAT_UNVERIFIED",
            "source_type": "prep_core",
            "usage": "knowledge_structure",
            "title": "未核实书目",
            "material_year": 2026,
            "verification_status": "unverified",
            "permissions": {"allow_tagging": False, "allow_external_model": False, "allow_citation": False, "allow_distribution": False},
        },
    ]
    evidence = [
        {
            "evidence_id": "EV_CC_685",
            "evidence_type": "statute",
            "issuing_authority": "全国人民代表大会",
            "title": "中华人民共和国民法典",
            "article_ref": "第685条",
            "promulgation_date": "2020-05-28",
            "effective_date": "2021-01-01",
            "expiry_or_replaced_date": None,
            "status": "in_force",
            "verified_at": "2026-12-25",
            "verification_method": "official_web_fetch",
            "verbatim_quote": True,
            "source_url": "https://flk.npc.gov.cn/detail2.html?ZmY4MDgwODE3MjlkMWVmZTAxNzI5ZDUwYjVjNTAwYmY%3D",
            "text_excerpt": "第六百八十五条 保证合同可以是单独订立的书面合同...",
        },
        {
            "evidence_id": "EV_GI_13",
            "evidence_type": "judicial_interpretation",
            "issuing_authority": "最高人民法院",
            "title": "民法典担保制度解释",
            "article_ref": "第13条",
            "promulgation_date": "2020-12-31",
            "effective_date": "2021-01-01",
            "expiry_or_replaced_date": None,
            "status": "in_force",
            "verified_at": "2026-12-25",
            "verification_method": "official_web_fetch",
            "verbatim_quote": True,
            "source_url": "https://www.court.gov.cn/fabu/xiangqing/282721.html",
            "text_excerpt": "第十三条 同一债务有两个以上第三人提供担保，各担保人在同一份合同书上签字、盖章或者按指印的...",
        },
        {
            "evidence_id": "EV_FUTURE",
            "evidence_type": "statute",
            "issuing_authority": "全国人大常委会",
            "title": "某未生效新法",
            "article_ref": "第1条",
            "promulgation_date": "2026-08-01",
            "effective_date": "2027-01-01",
            "expiry_or_replaced_date": None,
            "status": "not_yet_effective",
            "verified_at": "2026-12-25",
            "verification_method": "official_web_fetch",
            "verbatim_quote": True,
            "source_url": "https://flk.npc.gov.cn/detail2.html?future_demo",
            "text_excerpt": "尚未生效...",
        },
    ]
    valid_q = {
        "id": "Q01",
        "mode": "bar_exam_mock",
        "question_type": "single_choice",
        "topic_id": "civil.guarantee.co_surety_recourse",
        "points": 1.0,
        "target_year": 2026,
        "baseline_year": 2026,
        "is_preresearch": False,
        "legal_elements": ["共同担保", "同一份合同书签章", "内部追偿权"],
        "fact_variables": ["未约定相互追偿", "同一份担保合同签章"],
        "situation_dates": [{"event": "订立担保合同", "date": "2025-03-10"}],
        "knowledge_cutoff": "2026-06-01",
        "controversy_status": "settled",
        "material_refs": [
            {"material_id": "MAT_SYL_2026", "usage": "scope_lock", "ref_location": "民法第二十二章"},
            {"material_id": "MAT_PREP_CIVIL_2026", "usage": "knowledge_structure", "ref_location": "p424"},
        ],
        "evidence_refs": ["EV_GI_13"],
        "stem": "2025年3月10日，陈某向银行借款200万元，周某与吴某在同一份《担保合同》的担保人栏分别签字并按指印，未约定各自担保份额及相互追偿事项。借款到期陈某无力清偿，周某代为全额清偿。关于周某能否向吴某请求分担，下列说法正确的是：",
        "options": [
            {"key": "A", "text": "周某有权请求吴某按比例分担向陈某不能追偿的部分", "is_correct": True, "rationale": "符合担保制度解释第13条第2款同一份合同书签章规则"},
            {"key": "B", "text": "因未约定相互追偿，周某无权向吴某主张任何分担", "is_correct": False, "rationale": "忽略了同一份合同书签章的法定例外"},
            {"key": "C", "text": "周某可直接要求吴某分担100万元，无需考虑能否向陈某追偿", "is_correct": False, "rationale": "内部追偿仅针对向债务人不能追偿的部分"},
            {"key": "D", "text": "周某只能要求陈某清偿，不能向吴某主张分担", "is_correct": False, "rationale": "与第13条第2款冲突"},
        ],
        "answer": ["A"],
        "reasoning": "依《担保制度解释》第13条第2款，虽未约定相互追偿，但在同一份合同书上签字按指印，周某可请求吴某按比例分担向陈某不能追偿的部分。",
        "rubric": None,
        "review_status": "l1_passed",
    }
    return materials, evidence, valid_q


def expect_fail(name, questions, materials, evidence, needle):
    errs, _ = validate_batch(questions, materials, evidence)
    assert errs and any(needle in e for e in errs), f"Regression [{name}] FAILED to catch '{needle}'. Got: {errs}"
    print(f"  [OK] {name}")


def main():
    mats, evs, q0 = base_fixtures()

    # Baseline valid question (including Guarantee Interpretation Art. 13 counterexample)
    errs, _ = validate_batch([q0], mats, evs)
    assert not errs, f"Baseline valid question failed: {errs}"
    print("  [OK] 基准合法题（含担保制度解释第13条同一份合同书签章反例）通过")

    # R1: Recalled 2018+ mislabeled as official_past_exam
    m1 = copy.deepcopy(mats) + [{
        "material_id": "MAT_FAKE_OFF", "source_type": "official_past_exam", "usage": "style_calibration",
        "title": "2024真题", "material_year": 2024, "verification_status": "verified",
        "permissions": {"allow_tagging": True, "allow_external_model": True, "allow_citation": True, "allow_distribution": False},
    }]
    expect_fail("回忆题冒充官方题", [q0], m1, evs, "回忆题冒充官方题")

    # R2: 2026 prep book entering 2027 without preresearch flag
    q2 = copy.deepcopy(q0)
    q2["target_year"] = 2027
    q2["is_preresearch"] = False
    expect_fail("跨年未标预研", [q2], mats, evs, "跨年度拦截")

    # R3: Wrong material usage (prep_core used as case_design)
    q3 = copy.deepcopy(q0)
    q3["material_refs"][1]["usage"] = "case_design"
    expect_fail("两类书混标用途", [q3], mats, evs, "素材类型与用途不匹配")

    # R4: Prep book placed in evidence_refs
    q4 = copy.deepcopy(q0)
    q4["evidence_refs"] = ["MAT_PREP_CIVIL_2026"]
    expect_fail("辅导书混入证据链", [q4], mats, evs, "双链污染")

    # R5: Unverified material entering generation
    q5 = copy.deepcopy(q0)
    q5["material_refs"].append({"material_id": "MAT_UNVERIFIED", "usage": "knowledge_structure", "ref_location": "p1"})
    expect_fail("未核书目进入生成", [q5], mats, evs, "未核验")

    # R6: Not yet effective statute
    q6 = copy.deepcopy(q0)
    q6["evidence_refs"] = ["EV_FUTURE"]
    expect_fail("尚未生效条文拦截", [q6], mats, evs, "尚未生效")

    # R7: Case hierarchy mislabeling (reference case upgraded to guiding case)
    e7 = copy.deepcopy(evs) + [{
        "evidence_id": "EV_REF_CASE", "evidence_type": "spc_reference_case", "issuing_authority": "最高法",
        "title": "某参考案例", "article_ref": "入库编号2024-01", "promulgation_date": "2024-01-01",
        "effective_date": "2024-01-01", "expiry_or_replaced_date": None, "status": "in_force",
        "verified_at": "2026-12-25", "verification_method": "official_web_fetch", "verbatim_quote": True,
        "source_url": "https://rmfyalk.court.gov.cn/case/2024-01",
        "text_excerpt": "...", "case_usage": "analogous_binding",
    }]
    expect_fail("参考案例升格指导性案例", [q0], mats, e7, "不得升格为指导性案例")

    # R8: Active controversy entering bar_exam_mock single_choice
    q8 = copy.deepcopy(q0)
    q8["controversy_status"] = "active_controversy"
    expect_fail("激烈学说争议拦截", [q8], mats, evs, "争议点拦截")

    # R9: Single choice double answer
    q9 = copy.deepcopy(q0)
    q9["options"][1]["is_correct"] = True
    q9["answer"] = ["A", "B"]
    expect_fail("单选双解拦截", [q9], mats, evs, "单选题必须恰好 1 个正确项")

    # R10: Stem legal evaluation spoiler
    q10 = copy.deepcopy(q0)
    q10["stem"] += "经查，该行为构成表见代理。"
    expect_fail("题干法律定性剧透拦截", [q10], mats, evs, "事实与法律评价分离")

    # R11: Skin-swap dedup (only swap names & amounts)
    q11 = copy.deepcopy(q0)
    q11["id"] = "Q02"
    q11["legal_elements"] = ["共同担保", "签章", "分担"]
    q11["fact_variables"] = ["不同变量标签"]
    q11["stem"] = q0["stem"].replace("陈某", "李某").replace("周某", "张某").replace("吴某", "王某").replace("200万元", "500万元")
    expect_fail("只换人名和金额去重拦截", [q0, q11], mats, evs, "去实体化查重未通过")

    # R12: Student docx anti-leak assertion
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "leaked.docx"
        doc = Document()
        doc.add_paragraph("1. 某题干…… 参考答案：A")
        doc.save(str(p))
        try:
            assert_student_docx_clean(p, ["参考答案"])
            raise AssertionError("Anti-leak failed to catch leaked keyword!")
        except RuntimeError as ex:
            assert "ANTI-LEAK FAIL" in str(ex)
            print("  [OK] 学生卷防泄题断言拦截成功")

    # R13: Real-case adaptation claimed without real_case_source
    q13 = copy.deepcopy(q0)
    q13["case_adaptation"] = {"adaptation_mode": "real_case_adapted", "real_case_source": "", "adaptation_notes": "脱敏"}
    expect_fail("虚标真实案例改编（缺出处）拦截", [q13], mats, evs, "缺少可核验的 real_case_source")

    # R14: Viewpoint showcase objective question without explicit stance in stem
    q14 = copy.deepcopy(q0)
    q14["controversy_status"] = "viewpoint_showcase"
    q14["viewpoint_alignment"] = "结果无价值论"
    expect_fail("观点展示客观题缺显式前提拦截", [q14], mats, evs, "必须在题干中显式给定立场前提")

    # R15: Model-memory statutory hallucination blocked
    e15 = copy.deepcopy(evs)
    e15[0]["verification_method"] = "model_memory"
    expect_fail("模型记忆默写法条拦截", [q0], mats, e15, "严禁凭模型记忆入库")

    # R16: Generic homepage URL blocked
    e16 = copy.deepcopy(evs)
    e16[0]["source_url"] = "https://www.court.gov.cn/"
    expect_fail("泛官网首页敷衍链接拦截", [q0], mats, e16, "禁止仅填官网首页根目录")

    # R17: Multi-choice with only 1 correct answer blocked
    q17 = copy.deepcopy(q0)
    q17["question_type"] = "multi_choice"
    expect_fail("多选题仅有1个正确项拦截", [q17], mats, evs, "多选题必须有 2–4 个正确项")

    # R18: Indefinite-choice with 0 correct answers blocked
    q18 = copy.deepcopy(q0)
    q18["question_type"] = "indefinite_choice"
    q18["options"][0]["is_correct"] = False
    q18["answer"] = []
    expect_fail("不定项选择题无正确项拦截", [q18], mats, evs, "不定项选择题必须有 1–4 个正确项")

    # R19: Undergraduate course materials (course_syllabus / lecture_slides) + undergrad question types pass & export cleanly
    m_ug = copy.deepcopy(mats) + [
        {
            "material_id": "MAT_UG_SYL", "source_type": "course_syllabus", "usage": "course_scope_lock",
            "title": "民法学合同编本科教学大纲", "material_year": 2026, "verification_status": "verified",
            "permissions": {"allow_tagging": True, "allow_external_model": True, "allow_citation": True, "allow_distribution": False},
        },
        {
            "material_id": "MAT_UG_PPT", "source_type": "lecture_slides", "usage": "instructor_emphasis",
            "title": "第6讲_保证与混合共同担保讲义PPT", "material_year": 2026, "verification_status": "verified",
            "permissions": {"allow_tagging": True, "allow_external_model": True, "allow_citation": True, "allow_distribution": False},
        },
    ]
    q_ug_term = {
        "id": "UG01", "mode": "undergrad_final", "question_type": "term_definition",
        "topic_id": "ug.civil.guarantee.term", "points": 5.0, "difficulty": "easy", "knowledge_hops": 1,
        "legal_elements": ["保证合同", "书面要式"], "fact_variables": ["闭卷本科名词解释"],
        "situation_dates": [{"event": "闭卷期末考核", "date": "2026-01-10"}], "knowledge_cutoff": "2026-06-01",
        "controversy_status": "settled",
        "material_refs": [
            {"material_id": "MAT_UG_SYL", "usage": "course_scope_lock", "ref_location": "第6章"},
            {"material_id": "MAT_UG_PPT", "usage": "instructor_emphasis", "ref_location": "slide 12"},
        ],
        "evidence_refs": ["EV_CC_685"],
        "stem": "保证合同（名词解释）",
        "answer": ["保证合同是指保证人与债权人约定，当债务人不履行到期债务或者发生当事人约定的情形时，保证人履行债务或者承担责任的书面从合同。"],
        "reasoning": "依《民法典》第685条，紧扣定义、从属性与书面要式特征。",
        "rubric": {
            "framework": "属概念 + 核心特征 + 法律效果",
            "book_policy": "closed_book",
            "no_double_penalty_rule": "单题独立给分。",
            "criteria": [
                {"sub_question": "要点1", "issue": "定义与主体", "max_points": 3, "full_credit": "答出保证人与债权人约定代履行或担责", "partial_credit": "漏主体扣1分"},
                {"sub_question": "要点2", "issue": "从属性与书面形式", "max_points": 2, "full_credit": "答出从合同与书面形式", "partial_credit": "仅答一项得1分"},
            ],
        },
        "review_status": "l1_passed",
    }
    errs_ug, _ = validate_batch([q_ug_term], m_ug, evs)
    assert not errs_ug, f"Undergrad term_definition failed: {errs_ug}"
    with tempfile.TemporaryDirectory() as td:
        out_docx = Path(td) / "ug_student.docx"
        wl = {"student_paper_forbidden_keywords": ["参考答案", "标准答案", "正确答案", "evidence_refs"]}
        export_student_docx([q_ug_term], {"title": "本科期末测试卷", "exam_conditions": {"book_policy": "closed_book", "duration_minutes": 90}}, wl, out_docx)
        assert out_docx.exists()
    print("  [OK] 本科专属素材（教学大纲/教师课件）与名词解释全链路校验＋白名单导出通过")

    # R20: Undergraduate lecture_slides leaking into evidence_refs blocked
    q_ug_bad = copy.deepcopy(q_ug_term)
    q_ug_bad["evidence_refs"] = ["MAT_UG_PPT"]
    expect_fail("本科教师课件混入证据链拦截", [q_ug_bad], m_ug, evs, "双链污染")

    # R21: Fake hard difficulty tag with knowledge_hops=1 blocked
    q_fake_hard = copy.deepcopy(q0)
    q_fake_hard["difficulty"] = "hard"
    q_fake_hard["knowledge_hops"] = 1
    expect_fail("虚假标高难度（hard但仅1跳）拦截", [q_fake_hard], mats, evs, "难度标定不实")

    # R22: Strict syllabus scope check blocks out-of-syllabus local/obscure statute
    e_out = copy.deepcopy(evs) + [{
        "evidence_id": "EV_OUT_LOCAL", "evidence_type": "statute", "issuing_authority": "某市人大",
        "title": "某市养犬管理地方条例", "article_ref": "第5条", "promulgation_date": "2024-01-01",
        "effective_date": "2024-05-01", "expiry_or_replaced_date": None, "status": "in_force",
        "verified_at": "2026-12-25", "verification_method": "official_web_fetch", "verbatim_quote": True,
        "source_url": "https://flk.npc.gov.cn/detail2.html?local_demo", "text_excerpt": "...",
    }]
    q_out = copy.deepcopy(q0)
    q_out["evidence_refs"] = ["EV_OUT_LOCAL"]
    errs_out, _ = validate_batch([q_out], mats, e_out, strict_syllabus=True)
    assert errs_out and any("未匹配2026年法考官方大纲（全18科）附录法规目录" in e for e in errs_out), f"Strict syllabus failed: {errs_out}"
    print("  [OK] 严格大纲模式拦截超纲地方性法规")

    # R23: Undergraduate --course-dir private index build + query round-trip
    with tempfile.TemporaryDirectory() as td:
        cdir = Path(td) / "course_docs"
        cdir.mkdir()
        (cdir / "民法学教学大纲.md").write_text("本学期合同编重点考查违约责任、情势变更与第三人利益合同，不考海商法与票据法。任课教师强调从请求权基础出发。", encoding="utf-8")
        (cdir / "第5讲_情势变更课件笔记.txt").write_text("教师讲义重点：情势变更与商业风险的核心区别在于可预见性、可归责性与是否动摇合同基础，需对比不可抗力。", encoding="utf-8")
        out_db = Path(td) / "course.sqlite"
        skill_root = Path(__file__).resolve().parent.parent
        r_b = subprocess.run([sys.executable, str(skill_root / "scripts" / "build_local_index.py"), "--course-dir", str(cdir), "--course-name", "民法合同编", "--out-db", str(out_db)], capture_output=True, text=True)
        assert r_b.returncode == 0, f"Course index build failed: {r_b.stderr}"
        r_q = subprocess.run([sys.executable, str(skill_root / "scripts" / "query_corpus.py"), "--private-index", str(out_db), "--course-only", "--keyword", "情势变更 商业风险"], capture_output=True, text=True)
        assert r_q.returncode == 0 and "lecture_slides" in r_q.stdout, f"Course query failed: {r_q.stdout} {r_q.stderr}"
    print("  [OK] 本科课程私有目录建库（--course-dir）与 --course-only 检索闭环通过")

    # R24: Missing citation / wrong article number in evidence or reasoning blocked
    q_miss_ev = copy.deepcopy(q0)
    q_miss_ev["evidence_refs"] = []
    expect_fail("引文缺失（空evidence_refs）拦截", [q_miss_ev], mats, evs, "缺少 evidence_refs")

    e_wrong_art = copy.deepcopy(evs)
    e_wrong_art[1]["text_excerpt"] = "第十四条 这是一条张冠李戴的条文原文..."
    expect_fail("引文写错（条号与原文不符）拦截", [q0], mats, e_wrong_art, "引文写错")

    q_wrong_cite = copy.deepcopy(q0)
    q_wrong_cite["reasoning"] = "依据《担保制度解释》第99条，周某有权追偿。"
    expect_fail("引文写错（解析援引未核验条号）拦截", [q_wrong_cite], mats, evs, "引文写错或漏核")

    # R25: Missing key date OR key date earlier than effective_date blocked (current-law-only)
    q_no_date = copy.deepcopy(q0)
    q_no_date["situation_dates"] = []
    expect_fail("关键日期缺失拦截", [q_no_date], mats, evs, "关键日期缺失")

    q_early_date = copy.deepcopy(q0)
    q_early_date["situation_dates"] = [{"event": "订立担保合同", "date": "2020-06-01"}]
    expect_fail("关键日期早于施行日拦截", [q_early_date], mats, evs, "关键日期早于施行日拦截")

    # R26: Repealed old statute blocked (current-law-only, no old-law corpus)
    e_old = copy.deepcopy(evs) + [{
        "evidence_id": "EV_OLD_GUAR_19", "evidence_type": "statute", "issuing_authority": "全国人大常委会",
        "title": "中华人民共和国担保法", "article_ref": "第19条", "promulgation_date": "1995-06-30",
        "effective_date": "1995-10-01", "expiry_or_replaced_date": "2021-01-01", "status": "repealed",
        "verified_at": "2026-12-25", "verification_method": "pkulaw_mcp_fulltext", "verbatim_quote": True,
        "source_url": "https://www.pkulaw.com/chl/old19.html", "text_excerpt": "第十九条 当事人对保证方式没有约定...",
    }]
    q_old = copy.deepcopy(q0)
    q_old["evidence_refs"] = ["EV_OLD_GUAR_19"]
    q_old["reasoning"] = "依第19条处理。"
    q_old["options"][0]["rationale"] = "依第19条。"
    q_old["options"][1]["rationale"] = "依第19条。"
    q_old["options"][2]["rationale"] = "依第19条。"
    q_old["options"][3]["rationale"] = "依第19条。"
    expect_fail("只考现行法（废止旧法拦截）", [q_old], mats, e_old, "只考现行法拦截")

    # R27: Key fact modified after blind review without re-review blocked (stale fact hash)
    q_reviewed = copy.deepcopy(q0)
    q_reviewed["review_status"] = "l2_blind_passed"
    q_reviewed["blind_review"] = {
        "solver_answer": ["A"],
        "matched": True,
        "reviewed_fact_hash": compute_fact_hash(q_reviewed),
        "notes": "盲审通过",
    }
    errs_ok, _ = validate_batch([q_reviewed], mats, evs)
    assert not errs_ok and not check_formal_readiness([q_reviewed]), f"Fresh reviewed item failed: {errs_ok}"

    # Modify key fact without re-review!
    q_stale = copy.deepcopy(q_reviewed)
    q_stale["stem"] = q_stale["stem"].replace("在同一份《担保合同》的担保人栏分别签字并按指印", "分别单独签订了两份担保合同")
    expect_fail("改了关键事实却没重审拦截（L1）", [q_stale], mats, evs, "改了关键事实或答案却没重审")
    assert check_formal_readiness([q_stale]), "Formal export failed to block stale reviewed question!"
    print("  [OK] 改了关键事实却没重审拦截（正式出卷门禁）")

    # R28: Unreviewed question blocked from formal export (trial only) & Teacher docx includes version + official URL
    assert check_formal_readiness([q0]), "Formal export failed to block unreviewed draft/l1_passed question!"
    with tempfile.TemporaryDirectory() as td:
        p_t = Path(td) / "teacher.docx"
        ev_map = {e["evidence_id"]: e for e in evs}
        export_teacher_docx([q_reviewed], {"title": "共同担保测试"}, ev_map, p_t, release_mode="formal")
        t_text = "\n".join(p.text for p in Document(str(p_t)).paragraphs)
        assert "https://www.court.gov.cn/fabu/xiangqing/282721.html" in t_text and "版本/时效" in t_text
    print("  [OK] 未审完拦截正式出卷（仅允许试制稿）且教师卷附法条版本与官方链接通过")

    # R29: All 7 open-source knowledge packs (all 18 official subjects) load cleanly via doctor.py & query_corpus.py
    skill_root = Path(__file__).resolve().parent.parent
    r_doc = subprocess.run([sys.executable, str(skill_root / "scripts" / "doctor.py")], capture_output=True, text=True)
    assert r_doc.returncode == 0 and "18门官方科目" in r_doc.stdout, f"Doctor failed: {r_doc.stdout} {r_doc.stderr}"
    for subj_q, kw_q in [
        ("刑法", "正当防卫"),
        ("刑事诉讼法", "非法证据"),
        ("行政法", "行政复议"),
        ("民事诉讼法", "仲裁"),
        ("理论法", "宪法"),
        ("三国法", "外国国家豁免法"),
    ]:
        r_qq = subprocess.run([sys.executable, str(skill_root / "scripts" / "query_corpus.py"), "--subject", subj_q, "--keyword", kw_q], capture_output=True, text=True)
        assert r_qq.returncode == 0 and "syllabus_matches" in r_qq.stdout and "exam_dna_matches" in r_qq.stdout, f"Query failed for {subj_q}: {r_qq.stderr}"
    print("  [OK] 全18科（7大知识包）doctor体检与多学科语料检索闭环通过")

    # R30: --strict-syllabus recognizes statutes across all newly added subjects (刑法/刑诉/行政复议/仲裁/外国国家豁免法)
    e_multi = copy.deepcopy(evs) + [
        {
            "evidence_id": "EV_ADM_23", "evidence_type": "statute", "issuing_authority": "全国人大常委会",
            "title": "中华人民共和国行政复议法", "article_ref": "第23条", "promulgation_date": "2023-09-01",
            "effective_date": "2024-01-01", "expiry_or_replaced_date": None, "status": "in_force",
            "verified_at": "2026-12-26", "verification_method": "pkulaw_mcp_fulltext", "verbatim_quote": True,
            "source_url": "https://www.pkulaw.com/chl/demo_admin23.html#tiao_23",
            "text_excerpt": "第二十三条 有下列情形之一的，申请人应当先向行政复议机关申请行政复议...",
        },
        {
            "evidence_id": "EV_IMM_7", "evidence_type": "statute", "issuing_authority": "全国人大常委会",
            "title": "中华人民共和国外国国家豁免法", "article_ref": "第7条", "promulgation_date": "2023-09-01",
            "effective_date": "2024-01-01", "expiry_or_replaced_date": None, "status": "in_force",
            "verified_at": "2026-12-26", "verification_method": "pkulaw_mcp_fulltext", "verbatim_quote": True,
            "source_url": "https://www.pkulaw.com/chl/demo_imm7.html#tiao_7",
            "text_excerpt": "第七条 外国国家与包括中华人民共和国在内的其他国家的组织或者个人进行的商业活动...",
        },
    ]
    q_adm = copy.deepcopy(q0)
    q_adm["id"] = "Q_ADM_SYL"
    q_adm["evidence_refs"] = ["EV_ADM_23", "EV_IMM_7"]
    q_adm["reasoning"] = "依第23条与第7条分析。"
    for o in q_adm["options"]:
        o["rationale"] = "依第23条分析。"
    errs_syl, _ = validate_batch([q_adm], mats, e_multi, strict_syllabus=True)
    assert not errs_syl, f"Multi-subject strict_syllabus failed: {errs_syl}"
    print("  [OK] 严格大纲模式跨18科法规附录识别（行政复议法/外国国家豁免法）通过")

    # R31: Criminal law viewpoint_showcase with explicit doctrine premise PASSES
    q_crim_vp = copy.deepcopy(q0)
    q_crim_vp["id"] = "Q_CRIM_VP"
    q_crim_vp["controversy_status"] = "viewpoint_showcase"
    q_crim_vp["viewpoint_alignment"] = "按照具体符合说，打击错误构成故意杀人未遂与过失致人死亡的想象竞合"
    q_crim_vp["stem"] = "2025年4月1日，甲意图射杀乙，瞄准乙开枪却因枪法失误打偏击中一旁的丙致丙死亡。按照具体符合说，关于甲的刑事责任，下列哪一选项是正确的？"
    errs_vp, _ = validate_batch([q_crim_vp], mats, evs)
    assert not errs_vp, f"Criminal viewpoint_showcase failed: {errs_vp}"
    print("  [OK] 刑法观点展示题（显式给定学说前提）校验通过")

    # R32: Criminal stem legal-conclusion spoiler blocked
    q_crim_sp = copy.deepcopy(q0)
    q_crim_sp["stem"] = "2025年5月1日，甲持刀行凶，乙反击致甲重伤，乙的行为构成正当防卫。关于乙的刑事责任，下列说法正确的是："
    expect_fail("刑法题干法律定性剧透拦截", [q_crim_sp], mats, evs, "命中剧透表述")

    # R33: International treaty evidence (CISG / un.org or pkulaw.com) PASSES
    e_cisg = copy.deepcopy(evs) + [{
        "evidence_id": "EV_CISG_25", "evidence_type": "international_treaty", "issuing_authority": "联合国国际贸易法委员会",
        "title": "联合国国际货物销售合同公约", "article_ref": "第25条", "promulgation_date": "1980-04-11",
        "effective_date": "1988-01-01", "expiry_or_replaced_date": None, "status": "in_force",
        "verified_at": "2026-12-26", "verification_method": "official_web_fetch", "verbatim_quote": True,
        "source_url": "https://uncitral.un.org/en/texts/salegoods/conventions/sale_of_goods/cisg",
        "text_excerpt": "第二十五条 一方当事人违反合同的结果，如使另一方当事人蒙受损害，以致于实际上剥夺了他根据合同规定有权期待得到的东西，即为根本违反合同...",
    }]
    q_cisg = copy.deepcopy(q0)
    q_cisg["id"] = "Q_CISG"
    q_cisg["evidence_refs"] = ["EV_CISG_25"]
    q_cisg["reasoning"] = "依第25条根本违约标准分析。"
    for o in q_cisg["options"]:
        o["rationale"] = "依第25条分析。"
    errs_cisg, _ = validate_batch([q_cisg], mats, e_cisg)
    assert not errs_cisg, f"International treaty evidence failed: {errs_cisg}"
    print("  [OK] 国际条约证据类型（CISG / un.org）核验放行通过")

    # R34: NINE_VOL_TOC covers all 9 official books (all 18 subjects)
    from build_local_index import NINE_VOL_TOC
    covered_books = {row[1] for row in NINE_VOL_TOC}
    covered_subjs = {row[0] for row in NINE_VOL_TOC}
    assert len(covered_books) == 9 and len(covered_subjs) == 18, f"TOC coverage incomplete: books={len(covered_books)}, subjs={len(covered_subjs)}"
    print("  [OK] 九大本全9册/全18科页码映射完整度检查通过")

    # R35: Blind-review answer tampering & fake matched:true blocked in BOTH L1 and formal export
    q_fake_match = copy.deepcopy(q_reviewed)
    q_fake_match["blind_review"]["solver_answer"] = ["B"]  # disagrees with answer ["A"] despite matched=True!
    expect_fail("盲审假通过（solver_answer与answer不一致）拦截", [q_fake_match], mats, evs, "盲审答案与标准答案不一致")
    assert check_formal_readiness([q_fake_match]), "Formal gate missed solver_answer mismatch!"

    q_flip_ans = copy.deepcopy(q_reviewed)
    q_flip_ans["answer"] = ["B"]
    q_flip_ans["options"][0]["is_correct"] = False
    q_flip_ans["options"][1]["is_correct"] = True
    q_flip_ans["blind_review"]["solver_answer"] = ["B"]  # Even if attacker fakes solver_answer too, fact+answer hash catches it!
    expect_fail("盲审后篡改标准答案与solver_answer未重审拦截", [q_flip_ans], mats, evs, "改了关键事实或答案却没重审")

    q_trivial = copy.deepcopy(q_reviewed)
    q_trivial["difficulty"] = "hard"
    q_trivial["knowledge_hops"] = 3
    q_trivial["blind_review"]["reviewed_fact_hash"] = compute_fact_hash(q_trivial)
    q_trivial["blind_review"]["is_trivial_statute_recital"] = True
    expect_fail("盲审判定直白法条复述题禁出中高难正式卷拦截", [q_trivial], mats, evs, "直白法条复述题")

    # R36: export_docx.py --release-mode formal directly blocks L1 errors even if blind_review hash matches!
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        q_bad_l1 = copy.deepcopy(q_reviewed)
        q_bad_l1["situation_dates"] = [{"event": "早于施行日", "date": "2020-01-01"}]
        q_bad_l1["blind_review"]["reviewed_fact_hash"] = compute_fact_hash(q_bad_l1)
        (td_p / "q.json").write_text(json.dumps([q_bad_l1], ensure_ascii=False), encoding="utf-8")
        (td_p / "m.json").write_text(json.dumps(mats, ensure_ascii=False), encoding="utf-8")
        (td_p / "e.json").write_text(json.dumps(evs, ensure_ascii=False), encoding="utf-8")
        (td_p / "b.json").write_text(json.dumps({"blueprint_id": "BP1", "title": "测试卷", "knowledge_cutoff": "2026-06-01", "exam_conditions": {"book_policy": "closed_book", "duration_minutes": 30, "total_points": 1}}, ensure_ascii=False), encoding="utf-8")
        r_exp = subprocess.run([
            sys.executable, str(skill_root / "scripts" / "export_docx.py"),
            "--questions", str(td_p / "q.json"), "--materials", str(td_p / "m.json"),
            "--evidence", str(td_p / "e.json"), "--blueprint", str(td_p / "b.json"),
            "--out-dir", str(td_p / "out"), "--release-mode", "formal"
        ], capture_output=True, text=True)
        assert r_exp.returncode == 1 and "关键日期早于施行日" in r_exp.stderr, f"Formal export failed to enforce L1! {r_exp.returncode} {r_exp.stderr}"
    print("  [OK] 正式出卷CLI强制联动L1校验（杜绝带指纹绕过L1）拦截通过")

    # R37: Sub-article 第287条之二 vs 第287条 distinction + 合同第3条 no false-positive!
    e_subart = copy.deepcopy(evs) + [{
        "evidence_id": "EV_CR_287_2", "evidence_type": "statute", "issuing_authority": "全国人大常委会",
        "title": "中华人民共和国刑法", "article_ref": "第287条之二", "promulgation_date": "2023-12-29",
        "effective_date": "2024-03-01", "expiry_or_replaced_date": None, "status": "in_force",
        "verified_at": "2026-12-26", "verification_method": "pkulaw_mcp_fulltext", "verbatim_quote": True,
        "source_url": "https://www.pkulaw.com/chl/3b70bb09d2971662bdfb.html?way=mcp#tiao_287_2",
        "text_excerpt": "第二百八十七条之二 明知他人利用信息网络实施犯罪，为其犯罪提供互联网接入、服务器托管、网络存储、通讯传输等技术支持...",
    }]
    q_sub_bad = copy.deepcopy(q0)
    q_sub_bad["evidence_refs"] = ["EV_CR_287_2"]
    q_sub_bad["reasoning"] = "依据《刑法》第287条（漏写之二）定罪。"
    for o in q_sub_bad["options"]:
        o["rationale"] = "依第287条之二判断。"
    expect_fail("第X条之几子条号错引（第287条误替第287条之二）拦截", [q_sub_bad], mats, e_subart, "引文写错或漏核")

    q_sub_ok = copy.deepcopy(q_sub_bad)
    q_sub_ok["reasoning"] = "依据《刑法》第287条之二定罪，且双方所签合同第3条约定不阻却刑事责任。"
    errs_sub_ok, _ = validate_batch([q_sub_ok], mats, e_subart)
    assert not errs_sub_ok, f"Sub-article valid + 合同第3条 should pass! Got: {errs_sub_ok}"
    print("  [OK] 第287条之二精准识别且不误报“合同第3条”通过")

    # R38: Legal history channel passes for theory.history.* while blocking repealed PRC law smuggling!
    e_hist = copy.deepcopy(evs) + [{
        "evidence_id": "EV_HIST_TANG", "evidence_type": "historical_legal_source", "issuing_authority": "唐永徽律疏",
        "title": "唐律疏议", "article_ref": "名例律·化外人相犯条", "promulgation_date": "0653-01-01",
        "effective_date": "HISTORICAL", "expiry_or_replaced_date": None, "status": "in_force",
        "verified_at": "2026-12-26", "verification_method": "human_verified_original", "verbatim_quote": True,
        "source_url": "https://www.pkulaw.com/hist/tang_code",
        "text_excerpt": "诸化外人同类自相犯者，各依本俗法；异类相犯者，以法律论。",
    }]
    q_hist = copy.deepcopy(q0)
    q_hist["id"] = "Q_HIST_01"
    q_hist["topic_id"] = "theory.history.ancient_to_song_yuan"
    q_hist["situation_dates"] = [{"event": "唐永徽年间涉外案件审理", "date": "655年"}]
    q_hist["evidence_refs"] = ["EV_HIST_TANG"]
    q_hist["reasoning"] = "依《唐律疏议》化外人相犯原则，同国相犯依本俗法，异国相犯依唐律。"
    for o in q_hist["options"]:
        o["rationale"] = "依《唐律疏议》化外人相犯规则分析。"
    errs_hist, _ = validate_batch([q_hist], mats, e_hist)
    assert not errs_hist, f"Legal history question failed: {errs_hist}"

    q_smuggle = copy.deepcopy(q0)
    q_smuggle["topic_id"] = "civil.guarantee.recourse"
    q_smuggle["evidence_refs"] = ["EV_HIST_TANG"]
    expect_fail("正法科目借historical_legal_source偷渡旧法拦截", [q_smuggle], mats, e_hist, "仅限中国法律史")
    print("  [OK] 中国法律史史料通道放行且严禁正法科目偷渡旧法通过")

    # R39: Tightened --strict-syllabus blocks local rule containing national law name substring!
    e_local_trick = copy.deepcopy(evs) + [{
        "evidence_id": "EV_LOCAL_TRICK", "evidence_type": "statute", "issuing_authority": "某省人大常委会",
        "title": "某省中华人民共和国刑法实施细则", "article_ref": "第1条", "promulgation_date": "2024-01-01",
        "effective_date": "2024-03-01", "expiry_or_replaced_date": None, "status": "in_force",
        "verified_at": "2026-12-26", "verification_method": "official_web_fetch", "verbatim_quote": True,
        "source_url": "https://www.example.gov.cn/local/trick1.html",
        "text_excerpt": "第一条 地方细则测试...",
    }]
    q_trick = copy.deepcopy(q0)
    q_trick["evidence_refs"] = ["EV_LOCAL_TRICK"]
    q_trick["reasoning"] = "依第1条。"
    for o in q_trick["options"]:
        o["rationale"] = "依第1条。"
    errs_tr, _ = validate_batch([q_trick], mats, e_local_trick, strict_syllabus=True)
    assert errs_tr and any("未匹配2026年法考官方大纲（全18科）" in e for e in errs_tr), f"Failed to block substring-trick local statute: {errs_tr}"
    print("  [OK] 严格大纲收紧匹配成功拦截含国法子串的地方细则")

    # R40: Weak-model quality guardrails (typo field, hard without hops, length giveaway, bare art in option, all-distractor absolute words)
    q_typo = copy.deepcopy(q0)
    q_typo["reasoning_hops"] = 3
    expect_fail("弱模型字段拼写错误（reasoning_hops）拦截", [q_typo], mats, evs, "请改为 'knowledge_hops'")

    q_hard_none = copy.deepcopy(q0)
    q_hard_none["difficulty"] = "hard"
    q_hard_none.pop("knowledge_hops", None)
    expect_fail("hard题缺省knowledge_hops空值绕过拦截", [q_hard_none], mats, evs, "须显式填写 knowledge_hops >= 2")

    q_wm_bad = copy.deepcopy(q0)
    q_wm_bad["options"][0]["text"] = "周某依照第13条规定有权请求吴某按照各自承担份额的比例分担向债务人陈某不能追偿的部分且无需预先约定相互追偿"
    q_wm_bad["options"][1]["text"] = "周某绝对无权向吴某追偿"
    q_wm_bad["options"][2]["text"] = "周某一律不得要求分担"
    q_wm_bad["options"][3]["text"] = "凡是未约定均不可追偿"
    errs_wm, _ = validate_batch([q_wm_bad], mats, evs, strict_quality=True)
    assert any("裸法条序号" in e for e in errs_wm) and any("选项长度泄密" in e for e in errs_wm) and any("明显绝对词" in e for e in errs_wm), f"Weak-model guards missed: {errs_wm}"
    print("  [OK] 弱模型质量护栏（裸条号/长度泄密/全员绝对词）全部拦截通过")

    # R41: Essay sub_questions exported + Table XML anti-leak + audit docx reviewed_fact_hash check
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        q_essay = copy.deepcopy(q_reviewed)
        q_essay["id"] = "E01"
        q_essay["question_type"] = "essay"
        q_essay["sub_questions"] = ["（1）请论述法治体系的内涵。", "（2）请结合材料谈谈实施路径。"]
        q_essay["options"] = []
        q_essay["answer"] = ["略"]
        q_essay["rubric"] = {"framework": "总-分-总", "book_policy": "closed_book", "no_double_penalty_rule": "不重复扣分", "criteria": [{"sub_question": "1", "issue": "论述", "max_points": 1.0, "full_credit": "完整", "partial_credit": "部分"}]}
        p_es = td_p / "essay_student.docx"
        p_au = td_p / "audit.docx"
        wl = json.loads((skill_root / "templates" / "export-whitelist.json").read_text(encoding="utf-8"))
        export_student_docx([q_essay], {"title": "论述测试", "exam_conditions": {"book_policy": "closed_book", "duration_minutes": 60}}, wl, p_es)
        es_txt = "\n".join(p.text for p in Document(str(p_es)).paragraphs)
        assert "（1）请论述法治体系的内涵。" in es_txt and "（2）请结合材料谈谈实施路径。" in es_txt
        export_audit_docx([q_reviewed], {"blueprint_id": "BP1", "title": "试制", "knowledge_cutoff": "2026-06-01"}, {e["evidence_id"]: e for e in evs}, {m["material_id"]: m for m in mats}, p_au, release_mode="trial")
        au_txt = "\n".join(p.text for p in Document(str(p_au)).paragraphs)
        assert q_reviewed["blind_review"]["reviewed_fact_hash"] in au_txt and "试制稿" in au_txt
        # Inject forbidden keyword into a Word TABLE and verify assert_student_docx_clean catches it!
        d_tbl = Document()
        tbl = d_tbl.add_table(rows=1, cols=1)
        tbl.cell(0, 0).text = "隐藏在表格里的参考答案：选A"
        p_tbl = td_p / "leak_table.docx"
        d_tbl.save(str(p_tbl))
        try:
            assert_student_docx_clean(p_tbl, wl["student_paper_forbidden_keywords"])
            raise AssertionError("Table leak was not caught!")
        except RuntimeError as exc:
            assert "ANTI-LEAK FAIL" in str(exc)
    print("  [OK] 论述题子问渲染 + 表格XML防泄题 + 审校卷指纹与试制稿标识通过")

    # R42: exam_kit.py scaffold -> mask (zero leak) -> stamp (auto hash & reject mismatch) round-trip
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        kit = str(skill_root / "scripts" / "exam_kit.py")
        r_sc = subprocess.run([sys.executable, kit, "scaffold", "--mode", "bar_exam_mock", "--out-dir", str(td_p / "ws")], capture_output=True, text=True)
        assert r_sc.returncode == 0 and (td_p / "ws" / "questions.json").exists()
        (td_p / "q.json").write_text(json.dumps([q0], ensure_ascii=False), encoding="utf-8")
        (td_p / "e.json").write_text(json.dumps(evs, ensure_ascii=False), encoding="utf-8")
        r_mk = subprocess.run([sys.executable, kit, "mask", "--questions", str(td_p / "q.json"), "--evidence", str(td_p / "e.json"), "--out", str(td_p / "blind.json")], capture_output=True, text=True)
        assert r_mk.returncode == 0
        blind_raw = (td_p / "blind.json").read_text(encoding="utf-8")
        assert "is_correct" not in blind_raw and "rationale" not in blind_raw and "material_refs" not in blind_raw
        (td_p / "br_ok.json").write_text(json.dumps([{"question_id": "Q01", "solver_answer": ["A"], "is_unique_answer": True, "missing_facts": [], "difficulty_rating": 3, "is_trivial_statute_recital": False, "brief_reasoning": "唯一A"}], ensure_ascii=False), encoding="utf-8")
        r_st = subprocess.run([sys.executable, kit, "stamp", "--questions", str(td_p / "q.json"), "--blind-report", str(td_p / "br_ok.json")], capture_output=True, text=True)
        assert r_st.returncode == 0
        q_stamped = json.loads((td_p / "q.json").read_text(encoding="utf-8"))
        assert q_stamped[0]["review_status"] == "l2_blind_passed" and q_stamped[0]["blind_review"]["reviewed_fact_hash"] == compute_fact_hash(q_stamped[0])
        assert not validate_batch(q_stamped, mats, evs)[0]
    print("  [OK] exam_kit.py scaffold/mask(零泄答案)/stamp(自动指纹落盘) 全链路闭环通过")

    # R43: query_corpus.py compact mode is strictly leaner than --full mode
    r_cmp = subprocess.run([sys.executable, str(skill_root / "scripts" / "query_corpus.py"), "--subject", "刑法", "--keyword", "正当防卫"], capture_output=True, text=True)
    r_ful = subprocess.run([sys.executable, str(skill_root / "scripts" / "query_corpus.py"), "--subject", "刑法", "--keyword", "正当防卫", "--full"], capture_output=True, text=True)
    assert r_cmp.returncode == 0 and r_ful.returncode == 0 and len(r_cmp.stdout) < len(r_ful.stdout)
    print(f"  [OK] query_corpus.py 精简输出省Token验证通过（compact={len(r_cmp.stdout)}B < full={len(r_ful.stdout)}B）")

    print("\nALL 45 REGRESSION TESTS PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
