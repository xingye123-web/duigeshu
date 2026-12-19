"""Generate and verify UK Biobank reference tables (references.json, 参照值.csv, 参照值说明.md)."""
from __future__ import annotations

import csv
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent

FORBIDDEN_DOIS = {
    "10.1038/s41467-024-49542-0",
    "10.1038/s41467-024-54119-y",
}

FIELDS = [
    "id",
    "metric",
    "low_pct",
    "high_pct",
    "source",
    "database",
    "population",
    "denominator",
    "time_window",
    "definition",
    "basis",
    "comparable",
    "rounded_bounds",
]


def pct(part: int, total: int) -> str:
    val = Decimal(part) * Decimal(100) / Decimal(total)
    return str(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def build_rows() -> list[dict]:
    p_farmaki = pct(20068 + 1166, 457935 + 7102)       # 4.57
    p_eastwood_t2d = pct(20570 + 3273, 502665)         # 4.74
    p_eastwood_dm = pct(25336, 502665)                 # 5.04
    p_eclinm2023 = pct(10718, 204727 + 10718)          # 4.97
    p_broad_jdi = pct(20886 + 635, 459127)             # 4.69
    p_broad_cam4 = pct(25887, 475637)                  # 5.44
    p_broad_young_uncal = pct(13077 + 1076, 179923)    # 7.87
    p_broad_young_cal = pct(13077 + 1703, 179923)      # 8.21

    s_showcase = pct(103567, 502665)                   # 20.60
    s_doherty_an = pct(103578, 502665)                 # 20.61
    s_ramak = pct(103687, 502411)                      # 20.64
    s_eclinm2026 = pct(103712, 502358)                 # 20.65
    s_doherty_72h = pct(96600, 502665)                 # 19.22

    m_farmaki = pct(12310, 20068)                      # 61.34
    m_qiu = pct(14805, 23176)                          # 63.88
    m_dc2025 = pct(4829 - 1714, 4829)                  # 64.51

    d_ganna = pct(8532, 498103)                        # 1.71
    d_farmaki = pct(12974, 457935 + 7102)              # 2.79
    d_eclinm2023 = pct(11949, 226759)                  # 5.27
    d_scirep2024 = pct(27334, 254445)                  # 10.74
    d_showcase_lo = pct(56961, 502665)                 # 11.33
    d_showcase_hi = pct(56961, 502358)                 # 11.34
    d_dc2025_t2d = pct(679, 4829)                      # 14.06
    d_qiu_t2d = pct(3960, 23176)                       # 17.09
    d_qiu_ctrl = pct(4033, 46340)                      # 8.70
    d_jama2022_acc = pct(2179, 78500)                  # 2.78

    return [
        {
            "id": "ukb_prevalence_baseline_t2d",
            "metric": "prevalence",
            "low_pct": p_farmaki,
            "high_pct": p_eastwood_dm,
            "source": "10.1371/journal.pone.0162388 (Table 2, Table 4, Testing); 10.1136/bmjdrc-2019-000765 (Table 1); https://biobank.ndph.ox.ac.uk/showcase/field.cgi?id=2443",
            "database": "UK Biobank",
            "population": "2006–2010 年 UK Biobank 基线入组人群（40–69 岁；bmjdrc-2019-000765 限白人与南亚裔且协变量完整）",
            "denominator": "465,037（10.1136/bmjdrc-2019-000765）至 502,665（10.1371/journal.pone.0162388 全队列）",
            "time_window": "基线评估（2006–2010 年）",
            "definition": "基线自我报告医生诊断糖尿病（排除仅妊娠期糖尿病）或 Eastwood 算法判定 probable/possible T2D；bmjdrc-2019-000765 排除 30 岁前确诊者",
            "basis": (
                f"下限 21,234/465,037={p_farmaki}%（bmjdrc-2019-000765 Table 1：白人 20,068+南亚裔 1,166，分母 457,935+7,102）；"
                f"算法 T2D 23,843/502,665={p_eastwood_t2d}%（pone.0162388 Table 4 probable 20,570+possible 3,273，原文报 4.7%）；"
                f"上限 25,336/502,665={p_eastwood_dm}%（pone.0162388 Table 2 非妊娠医生诊断糖尿病，原文报 5.1%；含妊娠期为 26,408/502,665=5.25%）"
            ),
            "comparable": True,
        },
        {
            "id": "ukb_prevalence_nocvd_cancer",
            "metric": "prevalence",
            "low_pct": p_eclinm2023,
            "high_pct": p_eclinm2023,
            "source": "10.1016/j.eclinm.2023.102230 (Table 1, Methods)",
            "database": "UK Biobank",
            "population": "基线无心血管病、无癌症且协变量完整的子队列（226,759 人中 215,445 人有糖尿病判定记录）",
            "denominator": "215,445（204,727 无糖尿病 + 10,718 有糖尿病）",
            "time_window": "基线评估（2006–2010 年）",
            "definition": "既往糖尿病诊断、使用降糖药或基线空腹血糖>=11.1 mmol/L",
            "basis": f"10,718/215,445={p_eclinm2023}%（因剔除基线 CVD 与癌症及缺失值，入组口径窄于全队列，与全队列比对时 comparable=false）",
            "comparable": False,
        },
        {
            "id": "ukb_prevalence_broad_t2d_subcohorts",
            "metric": "prevalence",
            "low_pct": p_broad_jdi,
            "high_pct": p_broad_cam4,
            "source": "10.1111/jdi.14063 (Methods, Baseline characteristics, Table 1); 10.1002/cam4.71929 (Study Population, Ascertainment, Table 1)",
            "database": "UK Biobank",
            "population": "2006–2010 年 UK Biobank 基线近全队列排除后大样本（剔除缺失与继发多神经病后 N=459,127；或剔除基线癌症、缺糖尿病判定及非 T2D 后 N=475,637）",
            "denominator": "459,127（10.1111/jdi.14063，占 502,505 之 91.4%）至 475,637（10.1002/cam4.71929，占 502,412 之 94.7%）",
            "time_window": "基线评估（2006–2010 年）",
            "definition": "宽口径基线 T2D：自报、住院/诊断编码（ICD-10 E11 或入组前首次记录）、降糖药或基线 HbA1c >= 48 mmol/mol（6.5%）任一项（cam4.71929 另含随机血糖 >= 11.1 mmol/L）",
            "basis": (
                "未见未经剔除的 ~502k 全队列同时按自报/用药/HbA1c>=48/住院记录四项并集直报精确总分母的独立论文"
                "（注：10.1186/s12933-025-02626-7 提及四项并集基线全类型糖尿病 31,126 例但未给出精确总分母）。"
                f"可核实大样本 T2D 宽口径：jdi.14063 为 (20,886+635)/459,127={p_broad_jdi}%（原文 4.7%）；"
                f"cam4.71929 为 25,887/475,637={p_broad_cam4}%。因分母经排除处理且限 T2D，与未剔除全队列比对时 comparable=false"
            ),
            "comparable": False,
        },
        {
            "id": "ukb_prevalence_broad_all_dm_ehr",
            "metric": "prevalence",
            "low_pct": p_broad_young_uncal,
            "high_pct": p_broad_young_cal,
            "source": "10.1007/s00125-022-05824-0 (Methods, Results, Table 1)",
            "database": "UK Biobank",
            "population": "2006–2010 年 UK Biobank 具备入组 HbA1c 且连续关联一级诊疗（GP）与二级/住院 EHR 数据的约 45% 子队列（40–70 岁，含全类型糖尿病）",
            "denominator": "179,923（13,077 既往确诊 + 166,846 无既往史者）",
            "time_window": "基线评估（2006–2010 年）",
            "definition": "宽口径基线全类型糖尿病：既往确诊（自报、降糖药/监测处方、一级或二级/住院 EHR 及既往 HbA1c>=48/血糖达标）加入组时未确诊但基线 HbA1c >= 48 mmol/mol（6.5%）者",
            "basis": (
                f"既往确诊 13,077/179,923=7.27%（原文 7.3%）；"
                f"加未校准入组 HbA1c>=48 mmol/mol 的 1,076 例共 14,153/179,923={p_broad_young_uncal}%；"
                f"加按初级诊疗检测校准后 HbA1c>=48 mmol/mol 的 1,703 例共 14,780/179,923={p_broad_young_cal}%。"
                "因仅覆盖约 45% 关联 GP 数据子队列且包含 T1D 等各类型糖尿病，与全队列口径比对时 comparable=false"
            ),
            "comparable": False,
        },
        {
            "id": "ukb_subsample_accelerometer",
            "metric": "subsample",
            "low_pct": s_showcase,
            "high_pct": s_eclinm2026,
            "source": "10.1371/journal.pone.0169649 (Results, Fig 2, Table 1); 10.1371/journal.pmed.1003487 (Methods); 10.1016/j.eclinm.2026.103769 (Results); https://biobank.ndph.ox.ac.uk/showcase/field.cgi?id=90012",
            "database": "UK Biobank",
            "population": "2013–2015 年受邀佩戴 Axivity AX3 腕式三轴加速度计 7 天并交回可用原始数据的手环子样本（236,519 受邀，106,053 同意）",
            "denominator": "UK Biobank 基线全队列 502,358（10.1002/lrh2.70083）至 502,665（10.1371/journal.pone.0162388）",
            "time_window": "2013–2015 年手环采集期，占 2006–2010 年基线全队列比例",
            "definition": "收到可用原始加速度数据/导出平均加速度指标（Showcase Field 90012 为 103,567 人；Doherty 2017 收回 103,712、Table 1 纳入 103,578；Ramakrishnan 2021 为 103,687；eClinicalMedicine 2026 为 103,712、剔除退出后 103,660）",
            "basis": (
                f"下限 103,567/502,665={s_showcase}%（Showcase Field 90012）；"
                f"103,578/502,665={s_doherty_an}%（pone.0169649 Table 1）；"
                f"103,687/502,411={s_ramak}%（pmed.1003487）；"
                f"上限 103,712/502,358={s_eclinm2026}%（pone.0169649 Fig 2 & eclinm.2026.103769）"
            ),
            "comparable": True,
        },
        {
            "id": "ukb_subsample_acc_72h",
            "metric": "subsample",
            "low_pct": s_doherty_72h,
            "high_pct": s_doherty_72h,
            "source": "10.1371/journal.pone.0169649 (Results)",
            "database": "UK Biobank",
            "population": "手环子样本中满足有效佩戴时长（>=72 小时且 24 小时各时段均有数据）的参与者",
            "denominator": "502,665（全队列基线）",
            "time_window": "2013–2015 年手环采集期",
            "definition": "103,578 人中剔除 6,978 名佩戴时长不足者后剩余 96,600 人",
            "basis": f"96,600/502,665={s_doherty_72h}%（因含佩戴时长质控剔除，与未剔除的手环入组总数口径不同，comparable=false）",
            "comparable": False,
        },
        {
            "id": "ukb_male_in_t2d_baseline",
            "metric": "male",
            "low_pct": m_farmaki,
            "high_pct": m_qiu,
            "source": "10.1136/bmjdrc-2019-000765 (Table 1); 10.1186/s40779-025-00674-4 (Results, Table 1)",
            "database": "UK Biobank",
            "population": "UK Biobank 基线既往（prevalent）2 型糖尿病患者（bmjdrc-2019-000765 白人 T2D 20,068 例，另报南亚裔 1,166 例男性 62.5%；s40779-025-00674-4 全体既往 T2D 且风险因子完整者 23,176 例）",
            "denominator": "20,068（bmjdrc-2019-000765 白人 T2D）及 23,176（s40779-025-00674-4 既往 T2D）",
            "time_window": "基线评估（2006–2010 年）",
            "definition": "自报医生诊断糖尿病且排除 30 岁前确诊（bmjdrc-2019-000765）；或按 ADA 标准判定的基线既往 T2D（s40779-025-00674-4）",
            "basis": (
                f"下限 12,310/20,068={m_farmaki}%（原文报 61.3%，bmjdrc-2019-000765 Table 1；同表南亚裔报 62.5% 但括号内计数疑似排版重复 1166 未采纳作边界）；"
                f"上限 14,805/23,176={m_qiu}%（原文报 63.9%，s40779-025-00674-4 Table 1）"
            ),
            "comparable": True,
        },
        {
            "id": "ukb_male_in_t2d_diet",
            "metric": "male",
            "low_pct": m_dc2025,
            "high_pct": m_dc2025,
            "source": "10.2337/dc25-0344 (Table 1, Results)",
            "database": "UK Biobank",
            "population": "完成至少 2 次 24 小时膳食回顾（Oxford WebQ）且能量摄入合理的基线既往 T2D 子样本",
            "denominator": "4,829（其中女性 1,714 人，占比 36%）",
            "time_window": "基线及 2009–2012 年膳食调查子样本",
            "definition": "改进 Eastwood 算法（ICD-10、自报、护士访谈、用药、并发症、基线 HbA1c 与空腹血糖）确认的 T2D",
            "basis": f"(4,829-1,714)/4,829=3,115/4,829={m_dc2025}%（原文正文约计 65%；因限>=2 次膳食调查子样本，分母口径明显窄于全体 T2D，comparable=false）",
            "comparable": False,
        },
        {
            "id": "ukb_mortality_full_5_to_7y",
            "metric": "mortality",
            "low_pct": d_ganna,
            "high_pct": d_farmaki,
            "source": "10.1016/S0140-6736(15)60175-1 (Abstract); 10.1136/bmjdrc-2019-000765 (Results)",
            "database": "UK Biobank",
            "population": "UK Biobank 基线全队列近似全人群（Ganna 2015：498,103；Farmaki 2019：白人+南亚裔完整数据 465,037）",
            "denominator": "498,103（Ganna 2015）及 465,037（Farmaki 2019）",
            "time_window": "早期随访窗口：中位 4.9 年（Ganna 2015）至平均 7.0 年、截尾 2016-01-31（Farmaki 2019）",
            "definition": "国家死亡登记关联全因死亡（NHS Information Centre / NHS Central Register Scotland）",
            "basis": f"下限 8,532/498,103={d_ganna}%（4.9 年随访）；上限 12,974/465,037={d_farmaki}%（7.0 年随访）。仅当被核验论文同样基于全队列且随访约 5–7 年时可比",
            "comparable": True,
        },
        {
            "id": "ukb_mortality_showcase_40000",
            "metric": "mortality",
            "low_pct": d_showcase_lo,
            "high_pct": d_showcase_hi,
            "source": "https://biobank.ndph.ox.ac.uk/showcase/field.cgi?id=40000; 10.1002/lrh2.70083 (Results); 10.1371/journal.pone.0162388 (Table 1)",
            "database": "UK Biobank",
            "population": "UK Biobank 全体入组队列（Showcase Field 40000 Date of death）",
            "denominator": "502,358（10.1002/lrh2.70083）至 502,665（10.1371/journal.pone.0162388）",
            "time_window": "基线（2006–2010）至 Showcase 当前死亡登记累计更新（页面未标明当前精确分母与单一截尾日期）",
            "definition": "NHS 中央死亡登记关联（Data-Field 40000 记录有死亡日期的参与者 56,961 人）",
            "basis": f"56,961/502,665={d_showcase_lo}% 至 56,961/502,358={d_showcase_hi}%（分子来自 Showcase Field 40000，分母引自全队列论文；因缺 Showcase 同页当前在册分母与单一截尾日，记 comparable=false）",
            "comparable": False,
        },
        {
            "id": "ukb_mortality_t2d_11_to_13y",
            "metric": "mortality",
            "low_pct": d_dc2025_t2d,
            "high_pct": d_qiu_t2d,
            "source": "10.1186/s40779-025-00674-4 (Results, Table 2); 10.2337/dc25-0344 (Results, Table 2)",
            "database": "UK Biobank",
            "population": "UK Biobank 基线既往 2 型糖尿病患者（s40779-025-00674-4：N=23,176；dc25-0344：膳食调查子样本 N=4,829）",
            "denominator": "23,176（s40779-025-00674-4）及 4,829（dc25-0344）",
            "time_window": "随访至 2022-12-19/20（平均 11.3 年至最长 13.3 年）",
            "definition": "国家死亡登记关联全因死亡（T2D 按 ADA 标准或改进 Eastwood 算法判定）",
            "basis": f"下限 679/4,829={d_dc2025_t2d}%（dc25-0344，平均 11.3 年）；上限 3,960/23,176={d_qiu_t2d}%（s40779-025-00674-4，最长 13.3 年；同研究非 T2D 匹配对照为 4,033/46,340={d_qiu_ctrl}%）。仅适用于同期限 T2D 队列核验",
            "comparable": True,
        },
        {
            "id": "ukb_mortality_scirep_subcohort",
            "metric": "mortality",
            "low_pct": d_scirep2024,
            "high_pct": d_scirep2024,
            "source": "10.1038/s41598-024-75787-2 (Results)",
            "database": "UK Biobank",
            "population": "UK Biobank 消化系统疾病分析子队列（N=254,445）",
            "denominator": "254,445",
            "time_window": "随访至 2022-02（中位随访 154 个月，约 12.8 年）",
            "definition": "国家死亡登记关联全因死亡",
            "basis": f"27,334/254,445={d_scirep2024}%（原文报 10.7%；因纳入样本为 254,445 子集而非全队列 502k，comparable=false）",
            "comparable": False,
        },
        {
            "id": "ukb_mortality_nocvd_cancer_12y",
            "metric": "mortality",
            "low_pct": d_eclinm2023,
            "high_pct": d_eclinm2023,
            "source": "10.1016/j.eclinm.2023.102230 (Results, Methods)",
            "database": "UK Biobank",
            "population": "基线剔除 CVD 与癌症及缺失协变量的相对健康子队列",
            "denominator": "226,759",
            "time_window": "随访 12.17 年（截尾 2018-02 威尔士 / 2021-07 苏格兰 / 2021-09 英格兰）",
            "definition": "住院及死亡登记关联全因死亡",
            "basis": f"11,949/226,759={d_eclinm2023}%（因剔除基线 CVD 与癌症人群且限完整协变量，与全队列或患病人群均不同口径，comparable=false）",
            "comparable": False,
        },
        {
            "id": "ukb_mortality_acc_7y",
            "metric": "mortality",
            "low_pct": d_jama2022_acc,
            "high_pct": d_jama2022_acc,
            "source": "10.1001/jamainternmed.2022.4000 (Abstract, Results)",
            "database": "UK Biobank",
            "population": "UK Biobank 手环加速度计步数研究死亡结局分析样本（40–79 岁，剔除基线既往 CVD/癌症及无效佩戴等）",
            "denominator": "78,500",
            "time_window": "2013–2015 年佩戴起至 2021-10（中位随访 7.0 年）",
            "definition": "国家死亡登记关联全因死亡",
            "basis": f"2,179/78,500={d_jama2022_acc}%（手环子样本 7 年全因死亡；仅适用于手环子样本同随访期比对，与基线全队列比对时 comparable=false）",
            "comparable": False,
        },
    ]


def main() -> None:
    rows = build_rows()
    for row in rows:
        row["rounded_bounds"] = True
        for bad in FORBIDDEN_DOIS:
            assert bad not in row["source"] and bad not in row["basis"], f"Forbidden DOI found: {bad}"

    csv_path = OUT_DIR / "参照值.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            out_row = dict(row)
            out_row["comparable"] = "true" if row["comparable"] else "false"
            out_row["rounded_bounds"] = "true" if row["rounded_bounds"] else "false"
            writer.writerow(out_row)

    # Plugin v0.1 format: JSON array, every item has 'id' and all 11 fields required by engine/check.py
    refs_path = OUT_DIR / "references.json"
    refs_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {csv_path} and {refs_path} ({len(rows)} items)")


if __name__ == "__main__":
    main()
