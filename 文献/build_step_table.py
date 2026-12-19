"""Build 对比表.csv (25 daily-steps & health papers) from Europe PMC official API metadata with verbatim quote verification."""
from __future__ import annotations

import csv
import html
import json
import re
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
CACHE = OUT_DIR / "_cache_steps"

FIELDS = [
    "pmid",
    "年份",
    "标题",
    "人数",
    "年龄",
    "用什么设备计步",
    "看什么结果",
    "大约走多少步后曲线变平",
    "原文引句",
    "所在段落或页码",
    "doi",
    "许可证",
    "链接",
]


def clean_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


# 25 curated peer-reviewed studies (first 3 are mandatory seeds from #42).
# Fields not explicitly stated in the verified abstract are strictly left empty "".
CURATED = [
    {
        "pmid": "31141585",
        "人数": "16,741（Women's Health Study 合规佩戴者）",
        "年龄": "平均 72.0（SD 5.7）岁",
        "用什么设备计步": "accelerometer（醒时佩戴 7 天）",
        "看什么结果": "全因死亡（all-cause mortality）",
        "大约走多少步后曲线变平": "约 7,500 步/天（4,400 步/天起即显著低于 2,700 步/天）",
        "原文引句": "With more steps per day, mortality rates progressively decreased before leveling at approximately 7500 steps/d.",
        "段落": "Abstract (Conclusions and relevance)",
    },
    {
        "pmid": "35247352",
        "人数": "47,471（15 项国际队列荟萃分析）",
        "年龄": ">=18 岁（按 <60 岁与 >=60 岁分层）",
        "用什么设备计步": "",
        "看什么结果": "全因死亡（all-cause mortality）",
        "大约走多少步后曲线变平": ">=60 岁约 6,000–8,000 步/天；<60 岁约 8,000–10,000 步/天",
        "原文引句": "Restricted cubic splines showed progressively decreasing risk of mortality among adults aged 60 years and older with increasing number of steps per day until 6000-8000 steps per day and among adults younger than 60 years until 8000-10 000 steps per day.",
        "段落": "Abstract (Findings)",
    },
    {
        "pmid": "40713949",
        "人数": "系统综述 57 项研究（35 队列）；荟萃分析 31 项研究（24 队列）",
        "年龄": "成年人（adults）",
        "用什么设备计步": "device-measured daily steps（设备测量）",
        "看什么结果": "全因死亡、心血管病发病与死亡、癌症发病与死亡、2 型糖尿病、痴呆、抑郁症状、躯体功能、跌倒",
        "大约走多少步后曲线变平": "全因死亡、CVD 发病、痴呆与跌倒拐点约 5,000–7,000 步/天（CVD 死亡、癌症、T2D、抑郁症状呈线性负相关）",
        "原文引句": "For all-cause mortality, cardiovascular disease incidence, dementia, and falls, an inverse non-linear dose-response association was found, with inflection points at around 5000-7000 steps per day.",
        "段落": "Abstract (Findings)",
    },
    {
        "pmid": "32207799",
        "人数": "4,840（美国 NHANES 代表性样本）",
        "年龄": ">=40 岁（平均 56.8 岁）",
        "用什么设备计步": "accelerometer（最长佩戴 7 天）",
        "看什么结果": "全因死亡（主要）、心血管病与癌症死亡（次要）",
        "大约走多少步后曲线变平": "",
        "原文引句": "Compared with taking 4000 steps per day, taking 8000 steps per day was associated with significantly lower all-cause mortality (HR, 0.49 [95% CI, 0.44-0.55]), as was taking 12 000 steps per day (HR, 0.35 [95% CI, 0.28-0.45]).",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "34477847",
        "人数": "2,110（CARDIA 队列）",
        "年龄": "38–50 岁（平均 45.2，SD 3.6 岁）",
        "用什么设备计步": "accelerometer",
        "看什么结果": "早发全因死亡（41–65 岁）",
        "大约走多少步后曲线变平": "约 7,000 步/天及以上（高步数组较中等步数组未见进一步下降）",
        "原文引句": "This cohort study found that among Black and White men and women in middle adulthood, participants who took approximately 7000 steps/d or more experienced lower mortality rates compared with participants taking fewer than 7000 steps/d.",
        "段落": "Abstract (Conclusions and relevance)",
    },
    {
        "pmid": "36094529",
        "人数": "78,500（UK Biobank）",
        "年龄": "40–79 岁（平均 61，SD 8 岁）",
        "用什么设备计步": "wrist accelerometer（腕式加速度计）",
        "看什么结果": "全因死亡、心血管病与癌症发病及死亡",
        "大约走多少步后曲线变平": "约 10,000 步/天",
        "原文引句": "More daily steps were associated with a lower risk of all-cause (MRC, -0.08; 95% CI, -0.11 to -0.06), CVD (MRC, -0.10; 95% CI, -0.15 to -0.06), and cancer mortality (MRC, 95% CI, -0.11; -0.15 to -0.06) for up to approximately 10 000 steps.",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "36066874",
        "人数": "78,430（UK Biobank）",
        "年龄": "40–79 岁（平均 61.1，SD 7.9 岁）",
        "用什么设备计步": "wrist accelerometer（腕式加速度计）",
        "看什么结果": "新发全因痴呆（fatal and nonfatal incident dementia）",
        "大约走多少步后曲线变平": "最优剂量 9,826 步/天（最小有效剂量 3,826 步/天）",
        "原文引句": "The optimal dose (ie, exposure value at which the maximum risk reduction was observed) was 9826 steps (hazard ratio [HR], 0.49; 95% CI, 0.39-0.62) and the minimal dose (ie, exposure value at which the risk reduction was 50% of the observed maximum risk reduction) was 3826 steps (HR, 0.75; 95% CI, 0.67-0.83).",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "36537288",
        "人数": "20,152（8 项前瞻性研究荟萃分析）",
        "年龄": ">=18 岁（平均 63.2 ± 12.4 岁）",
        "用什么设备计步": "device-measured steps（设备测量）",
        "看什么结果": "致死及非致死心血管病事件（冠心病、卒中、心衰）",
        "大约走多少步后曲线变平": "",
        "原文引句": "Eight prospective studies (20 152 adults [ie, ≥18 years of age]) were included with device-measured steps and participants followed for CVD events.",
        "段落": "Abstract (Methods)",
    },
    {
        "pmid": "37555441",
        "人数": "226,889（17 项队列研究荟萃分析）",
        "年龄": "",
        "用什么设备计步": "",
        "看什么结果": "全因死亡与心血管死亡",
        "大约走多少步后曲线变平": "未见上限平台（全因死亡起效阈值 3,867 步/天，心血管死亡 2,337 步/天，越多越好）",
        "原文引句": "This meta-analysis demonstrates a significant inverse association between daily step count and all-cause mortality and CV mortality with more the better over the cut-off point of 3867 steps/day for all-cause mortality and only 2337 steps for CV mortality.",
        "段落": "Abstract (Conclusion)",
    },
    {
        "pmid": "37676198",
        "人数": "111,309（12 项研究荟萃分析）",
        "年龄": "",
        "用什么设备计步": "hip-worn accelerometers、wrist-worn accelerometers、pedometers",
        "看什么结果": "全因死亡与新发心血管病（incident CVD）",
        "大约走多少步后曲线变平": "最优剂量：全因死亡 8,763 步/天；新发 CVD 7,126 步/天",
        "原文引句": "Additional steps resulted in nonlinear risk reductions of all-cause mortality and incident CVD with an optimal dose at 8,763 (aHR: 0.40; 95% CI: 0.38-0.43) and 7,126 steps/d (aHR: 0.49; 95% CI: 0.45-0.55), respectively.",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "36216933",
        "人数": "6,042（All of Us Research Program）",
        "年龄": "中位 56.7（IQR 41.5–67.6）岁",
        "用什么设备计步": "Fitbit（参与者自有设备）",
        "看什么结果": "全表型慢性病发病（肥胖、睡眠呼吸暂停、GERD、重度抑郁、糖尿病、高血压等）",
        "大约走多少步后曲线变平": "糖尿病与高血压在 8,000–9,000 步/天以上不再进一步降风险（肥胖/睡眠呼吸暂停/GERD/抑郁 >8,200 步呈线性保护）",
        "原文引句": "The relationships with incident diabetes (n = 156) and hypertension (n = 482) were nonlinear with no further risk reduction above 8,000-9,000 steps.",
        "段落": "Abstract",
    },
    {
        "pmid": "39680407",
        "人数": "96,173（33 项观察性研究系统综述与荟萃分析）",
        "年龄": ">=18 岁（各研究均龄 18.6 至 91.2 岁）",
        "用什么设备计步": "objectively measured daily step counts（客观测量）",
        "看什么结果": "抑郁症状与抑郁发病风险",
        "大约走多少步后曲线变平": "横断面 7,500–9,999 步与 >=10,000 步效应相近；前瞻队列 >=7,000 步风险显著降低",
        "原文引句": "Pooled estimates from prospective cohort studies indicated that participants with 7000 or more steps/d had reduced risk of depression compared with their counterparts with fewer than 7000 steps/d (RR, 0.69; 95% CI, 0.62-0.77).",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "36976556",
        "人数": "3,101（美国 NHANES 2005–2006）",
        "年龄": ">=20 岁（平均 50.5，SD 18.4 岁）",
        "用什么设备计步": "accelerometer（佩戴 1 周）",
        "看什么结果": "10 年随访全因死亡与心血管死亡",
        "大约走多少步后曲线变平": "每周达到 >=8,000 步的天数在 3 天/周处趋于平缓（6,000–10,000 步阈值结果相似）",
        "原文引句": "The dose-response association for both all-cause and cardiovascular mortality risk was curvilinear; the protective association plateaued at 3 days per week. Different thresholds for the number of daily steps between 6000 and 10 000 yielded similar results.",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "38442950",
        "人数": "72,174（UK Biobank）",
        "年龄": "平均 61.1 ± 7.8 岁",
        "用什么设备计步": "device-based（UK Biobank 设备测量）",
        "看什么结果": "按久坐时间分层的全因死亡与新发心血管病",
        "大约走多少步后曲线变平": "全因死亡最低风险 9,000–10,500 步/天；新发 CVD 约 9,700 步/天",
        "原文引句": "Compared with the referent 2200 steps/day (5th percentile), the optimal dose (nadir of the curve) for all-cause mortality ranged between 9000 and 10 500 steps/day for high (HR (95% CI)=0.61 (0.51 to 0.73)) and low (0.69 (0.52 to 0.92)) sedentary time.",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "41660364",
        "人数": "88,012（UK Biobank）",
        "年龄": "平均 62.2（SD 7.8）岁",
        "用什么设备计步": "wrist-based accelerometer（佩戴 7 天）",
        "看什么结果": "新发主要不良心血管事件（MACE，联合睡眠时长分析）",
        "大约走多少步后曲线变平": "",
        "原文引句": "Among 88,012 participants (mean age 62.2 years [standard deviation, SD 7.8]), 3817 were diagnosed with MACE during follow-up (median 7.9 years [interquartile range, IQR 7.3-8.4]).",
        "段落": "Abstract (Findings)",
    },
    {
        "pmid": "32563261",
        "人数": ">30,000（17 项前瞻性研究系统综述）",
        "年龄": ">=18 岁",
        "用什么设备计步": "pedometer or accelerometer",
        "看什么结果": "全因死亡、心血管病发病与死亡、血糖异常",
        "大约走多少步后曲线变平": "低于 10,000 步/天即存在健康获益（剂量-反应曲线形状当时尚不明确）",
        "原文引句": "Evidence from longitudinal data consistently demonstrated that walking an additional 1000 steps per day can help lower the risk of all-cause mortality, and CVD morbidity and mortality in adults, and that health benefits are present below 10,000 steps per day.",
        "段落": "Abstract (Conclusions)",
    },
    {
        "pmid": "34417979",
        "人数": "7 项前瞻性队列（175,370 人年，2,310 例死亡）",
        "年龄": "普通人群（含 >70 岁亚组）",
        "用什么设备计步": "device-based step count（设备测量）",
        "看什么结果": "全因死亡（all-cause mortality）",
        "大约走多少步后曲线变平": "未见平台（2,700 至 17,000 步/天呈线性下降）",
        "原文引句": "Dose-response meta-analysis indicated a strong inverse association, wherein the risk decreased linearly from 2700 to17,000 steps per day.",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "38767892",
        "人数": "14,399（Women's Health Study 老年女性）",
        "年龄": ">=62 岁（平均 71.8，SD 5.6 岁）",
        "用什么设备计步": "accelerometer（连续佩戴 7 天）",
        "看什么结果": "全因死亡与心血管病（对比 MVPA 时长与步数指标）",
        "大约走多少步后曲线变平": "",
        "原文引句": "A total of 14 399 women (mean [SD] age, 71.8 [5.6] years) were included. The median (IQR) MVPA time and step counts were 62 (20-149) minutes per week and 5183 (3691-7001) steps per day, respectively.",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "41285792",
        "人数": "94,696（UK Biobank）",
        "年龄": "",
        "用什么设备计步": "accelerometer（UK Biobank 加速度计）",
        "看什么结果": "新发帕金森病（incident Parkinson's disease）",
        "大约走多少步后曲线变平": "",
        "原文引句": "For 94,696 valid participants and a median follow-up of 7.9 years, 407 incident PD cases occurred. Every 1000 steps higher were associated with 8% lower risk of PD (hazard ratio 0.92, 95% confidence interval 0.89-0.94).",
        "段落": "Abstract",
    },
    {
        "pmid": "40279651",
        "人数": "91,031（UK Biobank）",
        "年龄": "",
        "用什么设备计步": "wrist-worn accelerometer（佩戴 7 天）",
        "看什么结果": "新发非酒精性脂肪肝（incident NAFLD）",
        "大约走多少步后曲线变平": "未见平台（呈对数线性负相关，每增 1,000 步风险降 12%）",
        "原文引句": "Higher step count was log-linearly and inversely associated with risk of NAFLD. A 1000-step increase (representing 10 min of walking) was associated with a 12% (95% confidence interval, 10%-14%) lower hazard of NAFLD.",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "41899722",
        "人数": "12,636（ELSA-Brasil 第 3 波横断面）",
        "年龄": "",
        "用什么设备计步": "accelerometry（加速度计）",
        "看什么结果": "糖尿病（diabetes mellitus）",
        "大约走多少步后曲线变平": "保护性截断值 6,880 步/天（ROC 分析）",
        "原文引句": "A significant association was observed between daily step count and DM (OR = 0.76; 95% CI: 0.70-0.83). A cutoff point of 6880 steps/day was identified, with an area under the ROC curve of 0.58 (95% CI: 0.57-0.59).",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "39799282",
        "人数": "1,629（美国 NHANES 2005–2006 高血压成人）",
        "年龄": "",
        "用什么设备计步": "accelerometer",
        "看什么结果": "高血压成人的全因死亡与心血管死亡",
        "大约走多少步后曲线变平": "全因死亡 8,250 步/天、心血管死亡 9,700 步/天（超过后获益进入平台期）",
        "原文引句": "Mortality risks were significantly reduced with step counts to 8,250 steps/day for all-cause mortality and 9,700 steps/day for cardiovascular mortality. Beyond these thresholds, the benefits plateaued.",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "42598561",
        "人数": "20,950（日本大阪长期 App 用户）",
        "年龄": ">=40 岁（分层含 >=65 岁老年组）",
        "用什么设备计步": "mHealth app step counts（手机健康应用步数）",
        "看什么结果": "后续 6 个月医疗总费用",
        "大约走多少步后曲线变平": "约 10,000–12,000 步/天（点估计约 11,000 步/天）",
        "原文引句": "Predicted 6-month healthcare expenditures decreased steeply as daily steps increased from low activity levels and then leveled off at approximately 10,000-12,000 steps/day, indicating a non-linear association between daily steps and subsequent expenditures.",
        "段落": "Abstract",
    },
    {
        "pmid": "40703058",
        "人数": "11,903（ProPASS 联盟 6 个欧澳队列）",
        "年龄": "平均 54.7 ± 9.5 岁",
        "用什么设备计步": "thigh-worn accelerometry（大腿佩戴加速度计）",
        "看什么结果": "心血管代谢指标（BMI、腰围、血脂、HbA1c 及综合评分）",
        "大约走多少步后曲线变平": "",
        "原文引句": "The sample included 11 903 adults with a mean±SD age of 54.7±9.5 years, 54.9% female, a sleep regularity index of 78.7±10.4, and 10 206.4±3442.2 daily steps.",
        "段落": "Abstract (Results)",
    },
    {
        "pmid": "42122924",
        "人数": "120（大学生横断面样本）",
        "年龄": "18–25 岁",
        "用什么设备计步": "Xiaomi Mi Band 9（连续佩戴 7 天）",
        "看什么结果": "心肺耐力（20 m 折返跑）与抑郁/焦虑/压力症状（DASS-21）",
        "大约走多少步后曲线变平": "心理症状约 9,000 步/天趋于平缓（约 7,500 步/天已关联较低风险）",
        "原文引句": "Restricted cubic spline models showed inverse non-linear associations for mental health symptoms, with steeper inverse gradients at lower step-count levels and a tendency to level off at higher volumes, approximately around 9000 steps/day.",
        "段落": "Abstract (Results)",
    },
]


def main() -> None:
    raw = json.loads((CACHE / "candidates.json").read_text(encoding="utf-8"))
    by_pmid = {str(r.get("pmid") or "").strip(): r for r in raw}

    rows = []
    for item in CURATED:
        pmid = item["pmid"]
        meta = by_pmid.get(pmid)
        if not meta:
            raise KeyError(f"PMID {pmid} missing from candidates.json")
        abs_clean = clean_html(meta.get("abstractText", ""))
        quote = item["原文引句"]
        if quote not in abs_clean:
            raise ValueError(f"Quote mismatch for PMID {pmid}:\n  QUOTE: {quote}\n  ABS:   {abs_clean[:400]}")

        doi = str(meta.get("doi") or "").strip()
        page_info = str(meta.get("pageInfo") or "").strip()
        loc = f"{item['段落']}; pp. {page_info}" if page_info else item["段落"]
        lic = str(meta.get("license") or "").strip()
        if not lic:
            lic = "未标注/非开放获取（仅保留链接）"
        else:
            lic = lic.upper()

        rows.append(
            {
                "pmid": pmid,
                "年份": str(meta.get("pubYear") or ""),
                "标题": clean_html(meta.get("title", "")),
                "人数": item["人数"],
                "年龄": item["年龄"],
                "用什么设备计步": item["用什么设备计步"],
                "看什么结果": item["看什么结果"],
                "大约走多少步后曲线变平": item["大约走多少步后曲线变平"],
                "原文引句": quote,
                "所在段落或页码": loc,
                "doi": doi,
                "许可证": lic,
                "链接": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            }
        )

    csv_path = OUT_DIR / "对比表.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    cc_by_count = sum(1 for r in rows if r["许可证"] == "CC BY")
    print(f"Wrote {csv_path}: {len(rows)} papers ({cc_by_count} CC BY), ALL quotes verbatim-verified!")


if __name__ == "__main__":
    main()
