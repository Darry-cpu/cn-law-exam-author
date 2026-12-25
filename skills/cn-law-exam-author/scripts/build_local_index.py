#!/usr/bin/env python3
"""
Build an optional LOCAL private SQLite FTS5 index from user-owned PDFs across ALL 18 Bar Exam subjects:
  - All 9 Official 2026 Nine-Volume Guidebooks verified chapter-to-PDF page maps (NINE_VOL_TOC)
  - 2026 Case Analysis Guide Vol.1 (刑法/刑诉/行政法) + Vol.2 (民法/商法/民诉)
  - 2014-2025 Past Exams (Paper 1 + Paper 2 + Subjective, all 18 subjects)
  - Optional Undergraduate Course Materials (--course-dir: PDF/DOCX/MD/TXT)

IMPORTANT: The generated .sqlite file MUST stay in your local workspace (NEVER commit copyrighted
book text or past exam PDFs to public GitHub repos).
"""

import argparse
import re
import sqlite3
import sys
from pathlib import Path
from typing import Dict, List, Tuple

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    from docx import Document as DocxDocument
except ImportError:
    DocxDocument = None


# Verified 2026 Nine-Volume chapter page maps across ALL 9 Official Books (ALL 18 Subjects)
NINE_VOL_TOC: List[Tuple[str, str, int, str, int, int]] = [
    # ===== Book 1: 1法理学-26九大本 (PDF p15 = book p001, offset = +14) =====
    ("xi_thought", "1法理学-26九大本_compressed.pdf", 14, "习近平法治思想·第一章 形成发展及重大意义", 1, 4),
    ("xi_thought", "1法理学-26九大本_compressed.pdf", 14, "习近平法治思想·第二章 核心要义（十二个坚持★）", 5, 29),
    ("xi_thought", "1法理学-26九大本_compressed.pdf", 14, "习近平法治思想·第三章 实践要求", 30, 33),
    ("jurisprudence", "1法理学-26九大本_compressed.pdf", 14, "法理学·第一章 法的本体", 34, 69),
    ("jurisprudence", "1法理学-26九大本_compressed.pdf", 14, "法理学·第二章 法的运行（立法/实施/解释/推理/漏洞填补）", 70, 92),
    ("jurisprudence", "1法理学-26九大本_compressed.pdf", 14, "法理学·第三章 法的演进", 93, 103),
    ("jurisprudence", "1法理学-26九大本_compressed.pdf", 14, "法理学·第四章 法与社会 + 本学科重难点辨析", 104, 121),
    ("constitutional", "1法理学-26九大本_compressed.pdf", 14, "宪法·第一章 宪法基本理论", 122, 141),
    ("constitutional", "1法理学-26九大本_compressed.pdf", 14, "宪法·第二章 国家的基本制度(上)（基本经济制度★）", 142, 155),
    ("constitutional", "1法理学-26九大本_compressed.pdf", 14, "宪法·第三章 国家的基本制度(下)（选举/特区/基层群众自治★）", 156, 181),
    ("constitutional", "1法理学-26九大本_compressed.pdf", 14, "宪法·第四章 公民的基本权利和义务", 182, 199),
    ("constitutional", "1法理学-26九大本_compressed.pdf", 14, "宪法·第五章 国家机构", 200, 231),
    ("constitutional", "1法理学-26九大本_compressed.pdf", 14, "宪法·第六章 宪法的实施与监督 + 辨析", 232, 249),
    ("legal_history", "1法理学-26九大本_compressed.pdf", 14, "中国法律史·第一至三章（先秦/秦汉魏晋/隋唐宋元）", 250, 274),
    ("legal_history", "1法理学-26九大本_compressed.pdf", 14, "中国法律史·第四至六章（明清/民国/革命根据地）+ 辨析", 275, 320),
    ("judicial_ethics", "1法理学-26九大本_compressed.pdf", 14, "司法制度和法律职业道德·第一章 中国特色社会主义司法制度", 321, 377),
    ("judicial_ethics", "1法理学-26九大本_compressed.pdf", 14, "司法制度和法律职业道德·第二至六章（法官/检察官/律师/公证员等职业道德）+ 辨析", 378, 426),

    # ===== Book 2: 2民法-26九大本 (PDF p15 = book p001, offset = +14) =====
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

    # ===== Book 3: 3刑法-26九大本 (PDF p11 = book p001, offset = +10) =====
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第一至三章（刑法概说/犯罪概说/犯罪构成）", 3, 38),
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第四章 犯罪排除事由（正当防卫/紧急避险）", 39, 48),
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第五章 犯罪未完成形态（预备/未遂/中止）", 49, 57),
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第六至八章（共同犯罪/单位犯罪/罪数形态）", 58, 81),
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第九至十三章（刑罚/量刑/执行/消灭）+ 总论辨析", 82, 122),
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第十四至十六章（分论概说★/危害国安/危害公共安全罪）", 125, 148),
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第十七章 破坏社会主义市场经济秩序罪", 149, 187),
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第十八章 侵犯公民人身权利、民主权利罪", 188, 212),
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第十九章 侵犯财产罪", 213, 244),
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第二十至二十一章（妨害社会管理秩序罪/妨害司法罪★/危害国防利益罪）", 245, 295),
    ("criminal", "3刑法-26九大本_compressed.pdf", 10, "刑法·第二十二至二十四章（贪污贿赂罪★/渎职罪/军人违反职责罪）+ 分论辨析", 296, 328),

    # ===== Book 4: 4行政法-26九大本 (PDF p11 = book p001, offset = +10) =====
    ("administrative", "4行政法-26九大本_compressed.pdf", 10, "行政法·第一至四章（导论/基本原则/行政组织法/公务员法）", 1, 28),
    ("administrative", "4行政法-26九大本_compressed.pdf", 10, "行政法·第五至六章（抽象行政行为/具体行政行为概述）", 29, 49),
    ("administrative", "4行政法-26九大本_compressed.pdf", 10, "行政法·第七章 行政处罚（含治安管理处罚★）", 50, 62),
    ("administrative", "4行政法-26九大本_compressed.pdf", 10, "行政法·第八至九章（行政强制/行政许可）", 63, 78),
    ("administrative", "4行政法-26九大本_compressed.pdf", 10, "行政法·第十至十一章（行政协议/行政程序与政府信息公开）+ 辨析", 79, 103),
    ("administrative", "4行政法-26九大本_compressed.pdf", 10, "行政法·第十二章 行政复议（2023新行政复议法）", 105, 120),
    ("administrative", "4行政法-26九大本_compressed.pdf", 10, "行政法·第十三至十六章（行政诉讼受案范围/管辖/参加人）", 121, 168),
    ("administrative", "4行政法-26九大本_compressed.pdf", 10, "行政法·第十七至十九章（行政诉讼程序/证据与特殊规则/裁判与执行）", 169, 215),
    ("administrative", "4行政法-26九大本_compressed.pdf", 10, "行政法·第二十至二十三章（国家赔偿：行政赔偿与司法赔偿）+ 辨析", 216, 280),

    # ===== Book 5: 5民事诉讼法与仲裁制度-26九大本 (PDF p15 = book p001, offset = +14) =====
    ("civil_procedure", "5民事诉讼法与仲裁制度-26九大本_compressed.pdf", 14, "民诉·第一至三章（导论/基本原则与制度/诉）", 1, 18),
    ("civil_procedure", "5民事诉讼法与仲裁制度-26九大本_compressed.pdf", 14, "民诉·第四章 主管与管辖", 24, 37),
    ("civil_procedure", "5民事诉讼法与仲裁制度-26九大本_compressed.pdf", 14, "民诉·第五至六章（当事人/共同诉讼/第三人/诉讼代理人）", 38, 53),
    ("civil_procedure", "5民事诉讼法与仲裁制度-26九大本_compressed.pdf", 14, "民诉·第七至八章（民事证据与民事诉讼中的证明）", 54, 72),
    ("civil_procedure", "5民事诉讼法与仲裁制度-26九大本_compressed.pdf", 14, "民诉·第九至十章（法院调解/期间送达/保全与先予执行）", 73, 91),
    ("civil_procedure", "5民事诉讼法与仲裁制度-26九大本_compressed.pdf", 14, "民诉·第十一至十二章（普通程序/简易与小额诉讼程序）", 96, 114),
    ("civil_procedure", "5民事诉讼法与仲裁制度-26九大本_compressed.pdf", 14, "民诉·第十三至十六章（二审/再审/公益诉讼与第三人撤销之诉/裁判）", 115, 150),
    ("civil_procedure", "5民事诉讼法与仲裁制度-26九大本_compressed.pdf", 14, "民诉·第十七章 涉外民事诉讼程序（2023新民诉法涉外编）", 151, 166),
    ("civil_procedure", "5民事诉讼法与仲裁制度-26九大本_compressed.pdf", 14, "民诉·第十八至二十一章（特别程序/督促/公示催告/执行程序）", 170, 207),
    ("civil_procedure", "5民事诉讼法与仲裁制度-26九大本_compressed.pdf", 14, "民诉·第五编 仲裁制度★（2025新修订仲裁法：第二十二至二十八章）+ 辨析", 208, 276),

    # ===== Book 6: 6刑事诉讼法-26九大本 (PDF p13 = book p001, offset = +12) =====
    ("criminal_procedure", "6刑事诉讼法-26九大本_compressed.pdf", 12, "刑诉·第一至三章（概述/基本原则与认罪认罚/专门机关与参与人）", 4, 38),
    ("criminal_procedure", "6刑事诉讼法-26九大本_compressed.pdf", 12, "刑诉·第四至五章（管辖与回避）", 39, 52),
    ("criminal_procedure", "6刑事诉讼法-26九大本_compressed.pdf", 12, "刑诉·第六章 辩护与代理", 53, 69),
    ("criminal_procedure", "6刑事诉讼法-26九大本_compressed.pdf", 12, "刑诉·第七章 刑事证据（含2024五部门排非规程）", 70, 98),
    ("criminal_procedure", "6刑事诉讼法-26九大本_compressed.pdf", 12, "刑诉·第八至十章（强制措施/附带民事诉讼/期间送达）+ 总论辨析", 99, 132),
    ("criminal_procedure", "6刑事诉讼法-26九大本_compressed.pdf", 12, "刑诉·第十一至十三章（立案/侦查/审查起诉）", 135, 182),
    ("criminal_procedure", "6刑事诉讼法-26九大本_compressed.pdf", 12, "刑诉·第十四至十六章（审判概述/一审/二审与上诉不加刑）", 183, 247),
    ("criminal_procedure", "6刑事诉讼法-26九大本_compressed.pdf", 12, "刑诉·第十七至二十章（死刑复核/再审/涉外刑诉/执行）+ 分论辨析", 248, 285),
    ("criminal_procedure", "6刑事诉讼法-26九大本_compressed.pdf", 12, "刑诉·第二十一至二十五章（未成年人/和解/缺席审判/违法所得没收/强制医疗）+ 辨析", 287, 326),

    # ===== Book 7: 7商法-26九大本 (PDF p13 = book p001, offset = +12) =====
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

    # ===== Book 8: 8知识产权法-26九大本 (PDF p13 = book p001, offset = +12) =====
    ("ip", "8知识产权法-26九大本_compressed.pdf", 12, "知识产权法·第一至四章（概述/著作权/专利权/商标权+辨析）", 1, 45),
    ("economic", "8知识产权法-26九大本_compressed.pdf", 12, "经济法·第一章 竞争法★（反垄断法/反不正当竞争法2025修订）", 46, 67),
    ("economic", "8知识产权法-26九大本_compressed.pdf", 12, "经济法·第二至五章（消费者/银行/财税/土地房地产）", 68, 163),
    ("environmental", "8知识产权法-26九大本_compressed.pdf", 12, "环境资源法·第一至二章（生态环境保护法★/自然资源法★）", 164, 227),
    ("labor", "8知识产权法-26九大本_compressed.pdf", 12, "劳动与社会保障法·第一至二章（劳动法/社会保障法）", 228, 267),

    # ===== Book 9: 9三国法-26九大本 (PDF p13 = book p001, offset = +12) =====
    ("intl_public", "9三国法-26九大本_compressed.pdf", 12, "国际法·第一至四章（导论/主体与国家责任/海洋法与空间/个人国籍引渡）", 1, 62),
    ("intl_public", "9三国法-26九大本_compressed.pdf", 12, "国际法·第五至八章（外交领事/条约法/国际争端和平解决★/战争法）+ 辨析", 63, 113),
    ("intl_private", "9三国法-26九大本_compressed.pdf", 12, "国际私法·第一至四章（概述/主体/冲突规范/定性反致外国法查明）", 114, 167),
    ("intl_private", "9三国法-26九大本_compressed.pdf", 12, "国际私法·第五至七章（法律适用★/国际商事仲裁与诉讼/区际司法协助）+ 辨析", 168, 229),
    ("intl_economic", "9三国法-26九大本_compressed.pdf", 12, "国际经济法·第一至四章（CISG/Incoterms/国际海运保险/信用证支付）", 230, 288),
    ("intl_economic", "9三国法-26九大本_compressed.pdf", 12, "国际经济法·第五至七章（对外贸易法★/WTO/知识产权国际保护★与投资金融税法）+ 辨析", 289, 350),
]

SUBJECT_KEYWORD_RULES: Dict[str, Tuple[str, ...]] = {
    "criminal": ("刑法", "犯罪", "正当防卫", "紧急避险", "共同犯罪", "盗窃罪", "诈骗罪", "抢劫罪", "受贿罪", "贪污罪", "故意杀人", "自首", "累犯", "数罪并罚", "绑架罪", "掩饰、隐瞒"),
    "criminal_procedure": ("刑事诉讼", "侦查", "审查起诉", "非法证据", "认罪认罚", "取保候审", "监视居住", "批捕", "上诉不加刑", "附条件不起诉", "缺席审判", "死刑复核", "辩护律师"),
    "administrative": ("行政处罚", "行政许可", "行政强制", "行政复议", "行政诉讼", "政府信息公开", "国家赔偿", "行政协议", "治安管理处罚", "规范性文件", "复议机关"),
    "civil_procedure": ("民事诉讼", "级别管辖", "地域管辖", "协议管辖", "第三人撤销之诉", "执行异议", "再审", "小额诉讼", "诉前保全", "仲裁协议", "撤销仲裁裁决", "支付令", "公示催告"),
    "xi_thought": ("习近平法治思想", "全面依法治国", "中国特色社会主义法治体系", "依宪治国", "法治中国", "统筹推进国内法治和涉外法治"),
    "jurisprudence": ("法律规则", "法律原则", "法的渊源", "法律解释", "法律推理", "法律漏洞", "内部证成", "外部证成", "法系", "法律移植"),
    "constitutional": ("宪法", "全国人大", "常委会", "国务院", "备案审查", "选举权", "基层群众自治", "特别行政区", "基本权利", "立法法"),
    "legal_history": ("唐律疏议", "十恶", "八议", "秋审", "春秋决狱", "大明律", "大清新刑律", "马锡五", "亲亲得相首匿", "礼法合流"),
    "judicial_ethics": ("法官职业道德", "检察官职业道德", "律师执业", "法律援助", "公证员", "风险代理", "吊销律师执业证", "离任回避"),
    "intl_public": ("领海", "专属经济区", "大陆架", "外交代表", "领事官员", "国家豁免", "国际法院", "条约保留", "引渡", "反外国制裁"),
    "intl_private": ("冲突规范", "准据法", "外国法查明", "反致", "公共秩序保留", "经常居所地", "涉外民事关系法律适用法", "内地与香港", "区际司法协助"),
    "intl_economic": ("联合国国际货物销售合同公约", "CISG", "FOB", "CIF", "信用证", "提单", "无单放货", "反倾销", "反补贴", "保障措施", "世界贸易组织", "WTO"),
    "labor": ("劳动合同", "试用期", "工伤", "竞业限制", "劳务派遣", "社会保险", "经济补偿"),
    "environmental": ("环境保护", "排污许可", "生态环境", "生态破坏", "矿产资源", "环保公益诉讼"),
    "economic": ("反垄断", "反不正当竞争", "消费者权益", "食品安全", "土地管理", "个人所得税", "商业秘密"),
    "ip": ("著作权", "专利权", "商标权", "合理使用", "驰名商标", "职务发明"),
    "commercial": ("公司法", "股东会", "股权转让", "减资", "破产", "票据", "汇票", "合伙企业", "保险法", "海商法", "信托法"),
    "civil": ("民法典", "合同", "担保", "抵押", "质押", "留置", "保证", "物权", "善意取得", "无权处分", "侵权", "婚姻", "继承", "违约"),
}


def classify_subject(txt: str) -> str:
    best_subj = "civil"
    best_score = 0
    for subj, kws in SUBJECT_KEYWORD_RULES.items():
        sc = sum(txt.count(k) for k in kws)
        if sc > best_score:
            best_score = sc
            best_subj = subj
    return best_subj if best_score > 0 else "all"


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
            doc_group TEXT,       -- case_guide | past_exam | course_material
            source_type TEXT,     -- prep_case_guide | official_past_exam | recalled_past_exam | course_*
            year INTEGER,
            subject TEXT,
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


def index_case_guides(conn: sqlite3.Connection, guides_dir: Path) -> int:
    if PdfReader is None:
        print("  [SKIP] 未安装 pypdf，跳过 PDF 案例书建库")
        return 0
    cur = conn.cursor()
    total = 0

    # Vol.1 上册（刑法、刑诉、行政法）: offset +14 (PDF p15 = book p001)
    vol1_list = list(guides_dir.rglob("*案例分析指导用书上册*.pdf"))
    if vol1_list:
        pdf_path = vol1_list[0]
        reader = PdfReader(str(pdf_path))
        v1_ranges = [
            ("criminal", 15, 130),
            ("criminal_procedure", 131, 240),
            ("administrative", 241, 336),
            ("criminal", 337, 498),
            ("administrative", 499, len(reader.pages)),
        ]
        c1 = 0
        for subj, s_p, e_p in v1_ranges:
            e_p = min(e_p, len(reader.pages))
            for start in range(s_p, e_p + 1, 4):
                end = min(start + 3, e_p)
                texts = [(reader.pages[p - 1].extract_text() or "").strip() for p in range(start, end + 1)]
                joined = "\n".join(t for t in texts if t)
                if len(joined) < 80:
                    continue
                first_line = next((ln.strip() for ln in joined.splitlines() if len(ln.strip()) >= 4), f"案例上册P{start}-{end}")
                cur.execute(
                    "INSERT INTO docs (doc_group, source_type, year, subject, title, page_ref, source_file, content) VALUES (?,?,?,?,?,?,?,?)",
                    ("case_guide", "prep_case_guide", 2026, subj, first_line[:80], f"PDF p{start}-{end} (书内约p{start-14}-{end-14})", pdf_path.name, joined),
                )
                c1 += 1
        conn.commit()
        print(f"  [OK] 2026 案例分析指导用书上册（刑法/刑诉/行政）入库 {c1} 个切片")
        total += c1

    # Vol.2 下册（民法、商法、民诉）: offset +12 (PDF p13 = book p001)
    vol2_list = list(guides_dir.rglob("*案例分析指导用书下册*.pdf"))
    if vol2_list:
        pdf_path = vol2_list[0]
        reader = PdfReader(str(pdf_path))
        v2_ranges = [
            ("civil", 13, 174),
            ("commercial", 175, 256),
            ("civil_procedure", 257, 335),
            ("civil_commercial", 336, len(reader.pages)),
        ]
        c2 = 0
        for subj, s_p, e_p in v2_ranges:
            e_p = min(e_p, len(reader.pages))
            for start in range(s_p, e_p + 1, 4):
                end = min(start + 3, e_p)
                texts = [(reader.pages[p - 1].extract_text() or "").strip() for p in range(start, end + 1)]
                joined = "\n".join(t for t in texts if t)
                if len(joined) < 80:
                    continue
                first_line = next((ln.strip() for ln in joined.splitlines() if len(ln.strip()) >= 4), f"案例下册P{start}-{end}")
                cur.execute(
                    "INSERT INTO docs (doc_group, source_type, year, subject, title, page_ref, source_file, content) VALUES (?,?,?,?,?,?,?,?)",
                    ("case_guide", "prep_case_guide", 2026, subj, first_line[:80], f"PDF p{start}-{end} (书内约p{start-12}-{end-12})", pdf_path.name, joined),
                )
                c2 += 1
        conn.commit()
        print(f"  [OK] 2026 案例分析指导用书下册（民法/商法/民诉）入库 {c2} 个切片")
        total += c2

    return total


def index_past_exams(conn: sqlite3.Connection, past_dir: Path) -> int:
    if PdfReader is None or not past_dir.exists():
        print("  [SKIP] 未找到历年真题目录或未安装 pypdf")
        return 0
    cur = conn.cursor()
    count = 0
    for pdf_path in sorted(past_dir.glob("*.pdf")):
        name = pdf_path.name
        if ("答案" in name or "解析" in name) and "主观题及答案" not in name:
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
            subj = classify_subject(txt)
            cur.execute(
                "INSERT INTO docs (doc_group, source_type, year, subject, title, page_ref, source_file, content) VALUES (?,?,?,?,?,?,?,?)",
                ("past_exam", source_type, year, subj, f"{year}年真题样页（{name}）", f"p{idx}", name, txt),
            )
            count += 1
    conn.commit()
    print(f"  [OK] 2014–2025 历年全科目真题/回忆版入库 {count} 页")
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
    parser = argparse.ArgumentParser(description="Build local private SQLite FTS5 index (All 18 Bar Exam Subjects &/or Undergraduate Course)")
    parser.add_argument("--guides-dir", default=None, help="Optional: directory containing 2026 official guide PDFs (all 9 books + Case Vol.1/Vol.2)")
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
        print(f"  [OK] 2026 九大本（全部9册/全18科）章节页码映射表入库 {len(NINE_VOL_TOC)} 条")
        c1 = index_case_guides(conn, Path(args.guides_dir))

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
