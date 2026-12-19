"""Fetch 3 seed step-count papers and 25+ peer-reviewed daily steps & health papers via Europe PMC official API."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent
CACHE = OUT_DIR / "_cache_steps"
CACHE.mkdir(parents=True, exist_ok=True)
HEADERS = {"User-Agent": "Duigeshu-Literature/0.2 (Python-urllib)"}

# 3 mandatory seed PMIDs from #42 + landmark step-count & health DOIs/PMIDs
SEED_PMIDS = [
    "31141585",  # Lee et al. 2019 JAMA Intern Med (Older Women, 16,741)
    "35247352",  # Paluch et al. 2022 Lancet Public Health (15 cohorts meta-analysis)
    "40713949",  # Ding et al. 2025 Lancet Public Health (systematic review & dose-response meta-analysis)
]

LANDMARK_DOIS = [
    "10.1001/jama.2020.1382",         # Saint-Maurice et al. 2020 JAMA (NHANES)
    "10.1001/jamanetworkopen.2021.24516",  # Paluch et al. 2021 JAMA Netw Open (CARDIA)
    "10.1001/jamainternmed.2022.4000",     # del Pozo Cruz et al. 2022 JAMA Intern Med (UKB 78,500)
    "10.1001/jamaneurol.2022.2672",        # del Pozo Cruz et al. 2022 JAMA Neurol (dementia)
    "10.1161/CIRCULATIONAHA.122.061288",   # Paluch et al. 2023 Circulation (CVD 8 cohorts)
    "10.1093/eurjpc/zwad229",              # Banach et al. 2023 Eur J Prev Cardiol (17 cohorts)
    "10.1016/j.jacc.2023.07.029",          # Stens et al. 2023 JACC (12 cohorts)
    "10.1038/s41591-022-02012-w",          # Master et al. 2022 Nature Medicine (All of Us Fitbit)
    "10.1001/jamanetworkopen.2024.51208",  # Bizzozero-Peroni et al. 2024 JAMA Netw Open (depression)
    "10.1001/jamanetworkopen.2023.5174",   # Inoue et al. 2023 JAMA Netw Open (1-2 days 8000 steps)
    "10.1136/bjsports-2023-107221",        # Ahmadi et al. 2024 BJSM (UKB sedentary + steps)
    "10.1016/j.eclinm.2026.103769",        # UKB 88,012 step count & sleep MACE (CC BY)
    "10.1186/s12966-020-00978-9",          # Jayedi et al. 2022 / Hall et al. 2020 IJBNPA
    "10.1007/s40279-021-01536-4",          # Jayedi et al. 2022 Sports Med (16 cohorts)
    "10.1136/bjsports-2021-104749",        # Sheng et al. 2021 / Kraus et al.
    "10.2337/dc21-2145",                   # Garduno et al. 2022 Diabetes Care (OPACH older women)
    "10.1001/jamainternmed.2024.0892",     # Hamaya et al. 2024 JAMA Intern Med (time vs step goals)
    "10.1093/eurheartj/ehac272",           # Ahmadi / Dempsey / UKB
]


def epmc_search(query: str, page_size: int = 20) -> list[dict]:
    qs = urllib.parse.urlencode(
        {
            "query": query,
            "format": "json",
            "resultType": "core",
            "pageSize": str(page_size),
        }
    )
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?{qs}"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("resultList", {}).get("result", [])


def main() -> None:
    seen: dict[str, dict] = {}

    for pmid in SEED_PMIDS:
        res = epmc_search(f"EXT_ID:{pmid} AND SRC:MED", 1)
        if res:
            r = res[0]
            seen[pmid] = r
            print(f"SEED {pmid} | {r.get('pubYear')} | {r.get('pmcid')} | OA:{r.get('isOpenAccess')} | {r.get('license')} | {r.get('doi')}")

    for doi in LANDMARK_DOIS:
        try:
            res = epmc_search(f'DOI:"{doi}"', 1)
            if res:
                r = res[0]
                pmid = str(r.get("pmid") or r.get("doi"))
                if pmid not in seen:
                    seen[pmid] = r
                    print(f"LAND {pmid} | {r.get('pubYear')} | {r.get('pmcid')} | OA:{r.get('isOpenAccess')} | {r.get('license')} | {r.get('doi')} | {(r.get('title') or '')[:70]}")
        except Exception as e:
            print(f"LAND ERR {doi}: {e}")

    # Expand with fast relevance query for more OA step-count studies
    extra_qs = [
        'TITLE:"daily steps" AND (mortality OR cardiovascular OR diabetes OR dementia OR depression) AND OPEN_ACCESS:Y',
        'TITLE:"step count" AND (mortality OR cardiovascular OR diabetes OR cancer) AND OPEN_ACCESS:Y',
    ]
    for q in extra_qs:
        for r in epmc_search(q, 20):
            pmid = str(r.get("pmid") or "").strip()
            doi = str(r.get("doi") or "").strip()
            if not pmid or not doi:
                continue
            if doi in {"10.1038/s41467-024-49542-0", "10.1038/s41467-024-54119-y"}:
                continue
            tl = (r.get("title") or "").lower()
            if any(w in tl for w in ["protocol", "comment", "editorial", "letter", "erratum", "correction", "reply", "smartphone app"]):
                continue
            if pmid not in seen:
                seen[pmid] = r

    catalog_path = CACHE / "candidates.json"
    catalog_path.write_text(json.dumps(list(seen.values()), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {len(seen)} candidates to {catalog_path}")


if __name__ == "__main__":
    main()
