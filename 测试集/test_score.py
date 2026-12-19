"""Unit tests for 测试集/score.py."""

import json
import tempfile
import unittest
from pathlib import Path

from score import (
    canonical_sha256,
    compare_runs,
    load_predictions_dir,
    score_predictions,
    validate_prediction,
)


class TestScore(unittest.TestCase):
    def setUp(self) -> None:
        self.cases = [
            {"case_id": "C1", "split": "dev_correction", "expected_result": "不一致"},
            {"case_id": "C2", "split": "dev_correction", "expected_result": "不一致"},
            {"case_id": "C3", "split": "no_source_correction", "expected_result": "不一致"},
            {"case_id": "N1", "split": "normal_paper", "expected_result": "吻合"},
            {"case_id": "N2", "split": "normal_paper", "expected_result": "吻合"},
        ]

    def _pred(self, case_id: str, result: str) -> dict:
        return {
            "case_id": case_id,
            "圈住的数": "23.6%",
            "出处": "Results, p.3",
            "算式": "118381 / 502401 = 23.56%",
            "结果": result,
            "可能的正当原因": [],
            "建议": "复核原始入组编码",
        }

    def test_validate_prediction_ok_and_invalid(self) -> None:
        ok, errs = validate_prediction(self._pred("C1", "不一致"))
        self.assertTrue(ok)
        self.assertEqual(errs, [])

        bad = self._pred("C1", "造假")
        bad["可能的正当原因"] = "not-a-list"
        ok, errs = validate_prediction(bad)
        self.assertFalse(ok)
        self.assertEqual(len(errs), 2)

    def test_score_predictions_metrics(self) -> None:
        preds = [
            self._pred("C1", "不一致"),
            self._pred("C2", "无法核验"),
            self._pred("C3", "吻合"),
            self._pred("N1", "吻合"),
            self._pred("N2", "不一致"),
        ]
        report = score_predictions(self.cases, preds)
        s = report["summary"]
        self.assertEqual(s["total_cases"], 5)
        self.assertEqual(s["detected_count"], 1)
        self.assertEqual(s["unverifiable_on_error"], 1)
        self.assertEqual(s["verifiable_error_cases"], 2)
        self.assertAlmostEqual(s["detection_rate"], round(1 / 3, 4))
        self.assertAlmostEqual(s["verifiable_detection_rate"], 0.5)
        self.assertEqual(s["false_positive_count"], 1)
        self.assertEqual(s["unverifiable_on_normal"], 0)
        self.assertAlmostEqual(s["false_positive_rate"], 0.5)
        self.assertEqual(s["unverifiable_count"], 1)
        self.assertAlmostEqual(s["unverifiable_rate"], 0.2)
        self.assertAlmostEqual(s["schema_compliance_rate"], 1.0)

    def test_missing_prediction_counts_as_unverifiable_and_invalid_schema(self) -> None:
        preds = [self._pred("C1", "不一致")]
        report = score_predictions(self.cases, preds)
        s = report["summary"]
        self.assertEqual(s["missing_predictions"], 4)
        self.assertEqual(s["valid_schema_count"], 1)
        self.assertEqual(s["unverifiable_count"], 4)

    def test_string_results_count_without_six_fields(self) -> None:
        report = score_predictions(self.cases, {
            "C1": "不一致", "C2": "吻合", "C3": "无法核验", "N1": "不一致", "N2": self._pred("N2", "吻合"),
        })
        s = report["summary"]
        self.assertEqual(s["missing_predictions"], 0)
        self.assertEqual(s["valid_schema_count"], 1)
        self.assertEqual(s["detected_count"], 1)
        self.assertEqual(s["missed_as_consistent"], 1)
        self.assertEqual(s["unverifiable_on_error"], 1)
        self.assertEqual(s["false_positive_count"], 1)
        self.assertIn("missing field: 出处", report["cases"][0]["schema_errors"])

    def test_compare_runs(self) -> None:
        baseline = [
            self._pred("C1", "吻合"),
            self._pred("C2", "无法核验"),
            self._pred("C3", "无法核验"),
            self._pred("N1", "吻合"),
            self._pred("N2", "不一致"),
        ]
        plugin = [
            self._pred("C1", "不一致"),
            self._pred("C2", "不一致"),
            self._pred("C3", "不一致"),
            self._pred("N1", "吻合"),
            self._pred("N2", "吻合"),
        ]
        cmp_report = compare_runs(self.cases, baseline, plugin)
        self.assertAlmostEqual(cmp_report["delta"]["detection_rate"], 1.0)
        self.assertAlmostEqual(cmp_report["delta"]["false_positive_rate"], -0.5)

    def test_canonical_sha256_order_independent_for_dict_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "a.json"
            p2 = Path(tmp) / "b.json"
            p1.write_text(json.dumps([{"b": 2, "a": 1}], ensure_ascii=False), encoding="utf-8")
            p2.write_text(json.dumps([{"a": 1, "b": 2}], ensure_ascii=False), encoding="utf-8")
            self.assertEqual(canonical_sha256(p1), canonical_sha256(p2))


    def test_save_report_format_and_preds_dir(self) -> None:
        export_c1 = {
            "工具": "对个数 0.1.0",
            "核对记录": [
                {**self._pred("C1", "吻合"), "顺着查到的": False},
                {**self._pred("C1", "不一致"), "顺着查到的": True},
            ],
            "结论卡": [],
        }
        export_n1 = {
            "工具": "对个数 0.1.0",
            "核对记录": [{**self._pred("N1", "吻合"), "顺着查到的": False}],
            "结论卡": [],
        }
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "C1.json").write_text(json.dumps(export_c1, ensure_ascii=False), encoding="utf-8")
            Path(tmp, "N1.json").write_text(json.dumps(export_n1, ensure_ascii=False), encoding="utf-8")
            loaded = load_predictions_dir(tmp)
            report = score_predictions(self.cases[:1] + self.cases[3:4], loaded)
            self.assertEqual(report["summary"]["detected_count"], 1)
            self.assertEqual(report["summary"]["false_positive_count"], 0)
            self.assertAlmostEqual(report["summary"]["schema_compliance_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
