"""Unit tests for UK Biobank reference tables in 文献/."""
from __future__ import annotations

import csv
import json
import unittest
from decimal import Decimal
from pathlib import Path

DIR = Path(__file__).resolve().parent
FORBIDDEN = {"10.1038/s41467-024-49542-0", "10.1038/s41467-024-54119-y"}
REQUIRED_FIELDS = [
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


class TestUKBReferences(unittest.TestCase):
    def test_csv_schema_and_ranges(self) -> None:
        csv_path = DIR / "参照值.csv"
        self.assertTrue(csv_path.exists())
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames, REQUIRED_FIELDS)
            rows = list(reader)
        self.assertEqual(len(rows), 14)
        metrics_seen = set()
        for row in rows:
            metrics_seen.add(row["metric"])
            self.assertIn(row["metric"], {"prevalence", "subsample", "male", "mortality"})
            lo = Decimal(row["low_pct"])
            hi = Decimal(row["high_pct"])
            self.assertGreaterEqual(lo, Decimal("0"))
            self.assertLessEqual(lo, hi)
            self.assertLessEqual(hi, Decimal("100"))
            for field in REQUIRED_FIELDS:
                self.assertTrue(row[field].strip(), f"Empty field {field}")
            for bad in FORBIDDEN:
                self.assertNotIn(bad, row["source"])
                self.assertNotIn(bad, row["basis"])
            self.assertIn(row["comparable"], {"true", "false"})
        self.assertEqual(metrics_seen, {"prevalence", "subsample", "male", "mortality"})

    def test_references_json_matches_plugin_v01(self) -> None:
        items = json.loads((DIR / "references.json").read_text(encoding="utf-8"))
        self.assertIsInstance(items, list)
        ids = set()
        str_fields = ("id", "metric", "source", "database", "population", "denominator", "time_window", "definition", "basis", "low_pct", "high_pct")
        for item in items:
            self.assertIsInstance(item, dict)
            self.assertNotIn(item["id"], ids)
            ids.add(item["id"])
            for k in str_fields:
                self.assertIsInstance(item[k], str)
                self.assertTrue(item[k].strip(), f"Blank {k} in {item['id']}")
            self.assertIsInstance(item["comparable"], bool)
            self.assertIs(item["rounded_bounds"], True)
            self.assertLessEqual(Decimal(item["low_pct"]), Decimal(item["high_pct"]))
        self.assertIn("ukb_prevalence_baseline_t2d", ids)
        self.assertIn("ukb_prevalence_broad_t2d_subcohorts", ids)
        self.assertIn("ukb_prevalence_broad_all_dm_ehr", ids)
        self.assertIn("ukb_subsample_accelerometer", ids)
        self.assertIn("ukb_male_in_t2d_baseline", ids)
        by_id = {item["id"]: item for item in items}
        self.assertFalse(by_id["ukb_prevalence_broad_t2d_subcohorts"]["comparable"])
        self.assertFalse(by_id["ukb_prevalence_broad_all_dm_ehr"]["comparable"])


if __name__ == "__main__":
    unittest.main()
