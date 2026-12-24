#!/usr/bin/env python3
"""
Regression test suite for cn-law-exam-author (covers all v0.4 mandatory regressions + Art. 13 Guarantee counterexample).
"""

import copy
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from validate_exam import validate_batch
from export_docx import export_student_docx, assert_student_docx_clean
from docx import Document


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
            "text_excerpt": "保证合同可以是单独订立的书面合同...",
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
            "text_excerpt": "同一债务有两个以上第三人提供担保，各担保人在同一份合同书上签字、盖章或者按指印的...",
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

    print("\nALL 19 REGRESSION TESTS PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
