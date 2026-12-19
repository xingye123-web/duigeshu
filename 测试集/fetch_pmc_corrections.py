"""Fetch CC BY Author Correction and normal OA articles from Europe PMC.

Uses Python 3.12 standard library only (no web scraping; official REST API).
Run interactively in a network-enabled environment to collect raw candidates
and full-text JATS XML for verbatim verification.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

EPMC_SEARCH_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
EPMC_FULLTEXT_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
USER_AGENT = "DuigeshuBenchmarkBuilder/0.1 (CC-BY verification; Python-urllib)"
EXCLUDED_LOCKED_DOIS = {
    "10.1038/s41467-024-54119-y",
    "10.1038/s41467-026-79664-6",
}


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8")


def search_cc_by_corrections(page_size: int = 50, cursor: str = "*") -> dict:
    """Query Europe PMC for open-access CC BY Author Correction articles with full text."""
    query = 'OPEN_ACCESS:y AND HAS_FT:y AND LICENSE:"cc by" AND TITLE:"Author Correction"'
    params = urllib.parse.urlencode(
        {
            "query": query,
            "resultType": "core",
            "format": "json",
            "pageSize": str(page_size),
            "cursorMark": cursor,
        }
    )
    return _get_json(f"{EPMC_SEARCH_URL}?{params}")


def search_cc_by_normal_papers(topic_query: str, page_size: int = 30) -> dict:
    """Query Europe PMC for open-access CC BY research articles without correction titles."""
    query = (
        f'OPEN_ACCESS:y AND HAS_FT:y AND LICENSE:"cc by" AND ({topic_query}) '
        'AND NOT TITLE:"Correction" AND NOT TITLE:"Erratum" AND NOT TITLE:"Retraction"'
    )
    params = urllib.parse.urlencode(
        {
            "query": query,
            "resultType": "core",
            "format": "json",
            "pageSize": str(page_size),
        }
    )
    return _get_json(f"{EPMC_SEARCH_URL}?{params}")


def extract_xml_paragraphs(xml_text: str) -> list[str]:
    """Extract plain-text paragraphs from JATS XML."""
    root = ET.fromstring(xml_text)
    paragraphs: list[str] = []
    for p in root.iter("p"):
        text = "".join(p.itertext()).strip()
        if text:
            paragraphs.append(" ".join(text.split()))
    return paragraphs


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch CC BY Author Corrections from Europe PMC.")
    parser.add_argument("--out-dir", default="raw_pmc", help="Output directory for candidate JSON/XML.")
    parser.add_argument("--limit", type=int, default=50, help="Number of correction candidates to fetch.")
    parser.add_argument("--fetch-xml", action="store_true", help="Also download JATS XML for each PMCID.")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    data = search_cc_by_corrections(page_size=args.limit)
    results = data.get("resultList", {}).get("result", [])

    candidates = []
    for item in results:
        pmcid = item.get("pmcid")
        lic = str(item.get("license", "")).lower()
        doi = str(item.get("doi") or "")
        if not pmcid or "cc by" not in lic:
            continue
        entry = {
            "pmcid": pmcid,
            "pmid": item.get("pmid"),
            "doi": doi,
            "title": item.get("title"),
            "journal": item.get("journalInfo", {}).get("journal", {}).get("title"),
            "pub_year": item.get("pubYear"),
            "license": item.get("license"),
            "exclude_from_locked": doi.lower() in EXCLUDED_LOCKED_DOIS,
        }
        if args.fetch_xml:
            time.sleep(0.5)
            xml_text = _get_text(EPMC_FULLTEXT_URL.format(pmcid=pmcid))
            xml_path = out_dir / f"{pmcid}.xml"
            xml_path.write_text(xml_text, encoding="utf-8")
            entry["paragraphs"] = extract_xml_paragraphs(xml_text)
        candidates.append(entry)

    out_file = out_dir / "correction_candidates.json"
    out_file.write_text(json.dumps(candidates, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(candidates)} CC BY correction candidates to {out_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
