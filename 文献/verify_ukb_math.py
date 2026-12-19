"""Verify Strain 2020 / del Pozo Cruz 2022 metadata & build verified UK Biobank reference tables."""
from __future__ import annotations

import csv
import json
import urllib.parse
import urllib.request
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
HEADERS = {"User-Agent": "Duigeshu-RefBot/0.1"}


def check_abstract(doi: str) -> dict:
    u = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(
        {"query": f"DOI:{doi}", "format": "json", "resultType": "core", "pageSize": 1}
    )
    data = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=HEADERS), timeout=20).read().decode("utf-8"))
    res = data.get("resultList", {}).get("result", [])
    return res[0] if res else {}


def pct(part: int, total: int, places: str = "0.01") -> str:
    val = Decimal(part) * Decimal(100) / Decimal(total)
    return str(val.quantize(Decimal(places), rounding=ROUND_HALF_UP))


def main() -> None:
    for doi in ["10.1038/s41591-020-1012-3", "10.1001/jamainternmed.2022.4000"]:
        r = check_abstract(doi)
        print(f"=== {doi} | {r.get('pmcid')} | OA:{r.get('isOpenAccess')} | {r.get('license')} ===")
        print("TITLE:", r.get("title"))
        print("ABS:", r.get("abstractText", "")[:1200])

    # Print exact arithmetic checks
    print("\n=== ARITHMETIC CHECKS ===")
    checks = [
        ("prevalence_eastwood_t2d", 20570 + 3273, 502665),
        ("prevalence_eastwood_dm_nongest", 25336, 502665),
        ("prevalence_farmaki_t2d", 20068 + 1166, 457935 + 7102),
        ("prevalence_eclinm2023_dm", 10718, 204727 + 10718),
        ("subsample_doherty_received_over_502665", 103712, 502665),
        ("subsample_doherty_analyzed_over_502665", 103578, 502665),
        ("subsample_ramakrishnan_over_502411", 103687, 502411),
        ("subsample_eclinm2026_received_over_502358", 103712, 502358),
        ("subsample_showcase90012_over_502665", 103567, 502665),
        ("male_farmaki_white_t2d", 12310, 20068),
        ("male_qiu2025_t2d", 14805, 23176),
        ("male_dc2025_diet_t2d", 4829 - 1714, 4829),
        ("mort_ganna2015_4.9y", 8532, 498103),
        ("mort_farmaki2019_7.0y", 12974, 457935 + 7102),
        ("mort_eclinm2023_12.17y_nocvdca", 11949, 226759),
        ("mort_scirep2024_12.8y_sub", 27334, 254445),
        ("mort_showcase40000_over_502665", 56961, 502665),
        ("mort_showcase40000_over_502358", 56961, 502358),
        ("mort_qiu2025_t2d_13.3y", 3960, 23176),
        ("mort_qiu2025_ctrl_13.3y", 4033, 46340),
        ("mort_dc2025_t2d_11.3y", 679, 4829),
    ]
    for name, a, b in checks:
        print(f"  {name}: {a}/{b} = {pct(a, b, '0.01')}% ({pct(a, b, '0.001')}%)")


if __name__ == "__main__":
    main()
