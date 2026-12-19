"""Inspect fetched step-count candidates and dump clean verbatim abstracts for table curation."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "_cache_steps"


def clean_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def main() -> None:
    items = json.loads((CACHE / "candidates.json").read_text(encoding="utf-8"))
    lines = []
    for idx, r in enumerate(items, 1):
        pmid = r.get("pmid", "")
        pmcid = r.get("pmcid", "")
        doi = r.get("doi", "")
        year = r.get("pubYear", "")
        journal = (r.get("journalInfo") or {}).get("journal", {}).get("title", "") or r.get("journalTitle", "")
        page_info = r.get("pageInfo", "")
        oa = r.get("isOpenAccess", "")
        lic = r.get("license", "") or ""
        title = clean_html(r.get("title", ""))
        abstract = clean_html(r.get("abstractText", ""))
        lines.append(f"[{idx:02d}] PMID:{pmid} | PMCID:{pmcid} | DOI:{doi} | {year} | {journal} | pp:{page_info} | OA:{oa} | lic:{lic}")
        lines.append(f"  TITLE: {title}")
        lines.append(f"  ABS: {abstract}")
        lines.append("")
    out = CACHE / "candidates_abstracts.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out} ({len(items)} items, {out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
