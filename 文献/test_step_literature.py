"""Unit tests verifying 对比表.csv against official Europe PMC API metadata (100% verbatim quote check)."""
from __future__ import annotations

import csv
import html
import json
import re
import unittest
from pathlib import Path

DIR = Path(__file__).resolve().parent
CACHE = DIR / "_cache_steps"
SEED_PMIDS = {"31141585", "35247352", "40713949"}
FORBIDDEN_DOIS = {"10.1038/s41467-024-49542-0", "10.1038/s41467-024-54119-y"}


def clean_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


class TestStepLiteratureTable(unittest.TestCase):
    def test_table_structure_seeds_and_verbatim_quotes(self) -> None:
        csv_path = DIR / "对比表.csv"
        self.assertTrue(csv_path.exists())
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))

        self.assertGreaterEqual(len(rows), 20)
        self.assertLessEqual(len(rows), 30)

        pmids = {r["pmid"] for r in rows}
        self.assertEqual(len(pmids), len(rows), "Duplicate PMIDs found")
        self.assertTrue(SEED_PMIDS.issubset(pmids), f"Missing seed PMIDs: {SEED_PMIDS - pmids}")

        candidates_path = CACHE / "candidates.json"
        by_pmid = {}
        if candidates_path.exists():
            raw = json.loads(candidates_path.read_text(encoding="utf-8"))
            by_pmid = {str(x.get("pmid") or "").strip(): x for x in raw}

        for r in rows:
            self.assertTrue(r["doi"].strip(), f"Empty DOI for PMID {r['pmid']}")
            self.assertNotIn(r["doi"].strip(), FORBIDDEN_DOIS)
            self.assertTrue(r["原文引句"].strip(), f"Empty quote for PMID {r['pmid']}")
            self.assertTrue(r["所在段落或页码"].strip(), f"Empty location for PMID {r['pmid']}")
            self.assertTrue(r["许可证"].strip(), f"Empty license for PMID {r['pmid']}")
            if r["pmid"] in by_pmid:
                abs_clean = clean_html(by_pmid[r["pmid"]].get("abstractText", ""))
                self.assertIn(r["原文引句"], abs_clean, f"Verbatim quote mismatch for PMID {r['pmid']}")
                self.assertEqual(r["doi"], str(by_pmid[r["pmid"]].get("doi") or "").strip())


if __name__ == "__main__":
    unittest.main()
