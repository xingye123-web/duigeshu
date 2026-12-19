"""Scoring and hash-locking utility for the 对个数 (Check-the-Numbers) benchmark.

Uses Python 3.12 standard library only.
Evaluates predictions matching the agreed 6-field JSON schema:
  {"圈住的数", "出处", "算式", "结果", "可能的正当原因", "建议"}
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = (
    "圈住的数",
    "出处",
    "算式",
    "结果",
    "可能的正当原因",
    "建议",
)
VALID_RESULTS = {"吻合", "不一致", "无法核验"}


def canonical_sha256(path: str | Path) -> str:
    """Compute a deterministic SHA-256 hash of a JSON dataset file."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_prediction(pred: dict[str, Any]) -> tuple[bool, list[str]]:
    """Validate that a prediction conforms to the 6-field output schema."""
    errors: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in pred:
            errors.append(f"missing field: {field}")

    if "结果" in pred and pred["结果"] not in VALID_RESULTS:
        errors.append(f"invalid 结果: {pred['结果']!r}")
    if "可能的正当原因" in pred and not isinstance(pred["可能的正当原因"], list):
        errors.append("可能的正当原因 must be a list")
    for text_field in ("圈住的数", "出处", "算式", "建议"):
        if text_field in pred and not isinstance(pred[text_field], str):
            errors.append(f"{text_field} must be a string")
    return (len(errors) == 0), errors


def _normalize_record(pred: dict[str, Any]) -> tuple[dict[str, Any], bool, list[str]]:
    """Normalize either a direct 6-field prediction or a save_report() export JSON.

    save_report() from mcp_server.py exports:
      {"工具": ..., "核对记录": [{...6 fields...}, ...], "结论卡": [...]}
    When multiple chained checks exist in 核对记录, prioritize "不一致" if any check
    flagged a discrepancy, otherwise "吻合" if any verified check matched, else "无法核验".
    """
    if "核对记录" in pred and isinstance(pred["核对记录"], list):
        records = [r for r in pred["核对记录"] if isinstance(r, dict)]
        if not records:
            return {"结果": "无法核验"}, False, ["empty 核对记录"]

        all_ok = True
        all_errors: list[str] = []
        for idx, rec in enumerate(records):
            ok, errs = validate_prediction(rec)
            if not ok:
                all_ok = False
                all_errors.extend(f"核对记录[{idx}]: {e}" for e in errs)

        chosen = None
        for target in ("不一致", "吻合", "无法核验"):
            for rec in records:
                if rec.get("结果") == target:
                    chosen = rec
                    break
            if chosen is not None:
                break
        if chosen is None:
            chosen = records[0]
        return chosen, all_ok, all_errors

    ok, errs = validate_prediction(pred)
    return pred, ok, errs


def _index_predictions(raw_preds: Any) -> dict[str, dict[str, Any]]:
    """Normalize prediction input (list or dict) into a case_id -> record mapping."""
    if isinstance(raw_preds, dict):
        if "results" in raw_preds and isinstance(raw_preds["results"], list):
            raw_preds = raw_preds["results"]
        else:
            return {str(k): {"结果": v} if isinstance(v, str) else v
                    for k, v in raw_preds.items() if isinstance(v, (dict, str))}

    if not isinstance(raw_preds, list):
        raise ValueError("Predictions JSON must be a list of objects or a dict keyed by case_id.")

    indexed: dict[str, dict[str, Any]] = {}
    for item in raw_preds:
        if not isinstance(item, dict) or "case_id" not in item:
            raise ValueError("Each prediction item in a list must be an object with 'case_id'.")
        indexed[str(item["case_id"])] = item
    return indexed


def load_predictions_dir(preds_dir: str | Path) -> dict[str, dict[str, Any]]:
    """Load per-case JSON prediction files (e.g., DEV-001.json from save_report) in a directory."""
    loaded: dict[str, dict[str, Any]] = {}
    for path in sorted(Path(preds_dir).glob("*.json")):
        loaded[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def _rate(numerator: int, denominator: int) -> float | None:
    """Return numerator / denominator rounded to 4 decimals, or None if denominator is 0."""
    if denominator == 0:
        return None
    return round(numerator / denominator, 4)


def score_predictions(
    cases: list[dict[str, Any]],
    raw_predictions: Any,
) -> dict[str, Any]:
    """Score predictions against ground-truth benchmark cases."""
    preds_by_id = _index_predictions(raw_predictions)

    total = len(cases)
    valid_schema = 0
    error_total = 0
    detected = 0
    missed_consistent = 0
    normal_total = 0
    false_positives = 0
    unverifiable_total = 0
    unverifiable_error = 0
    unverifiable_normal = 0
    missing_predictions = 0

    split_stats: dict[str, dict[str, int]] = {}
    per_case: list[dict[str, Any]] = []

    for case in cases:
        cid = str(case["case_id"])
        split = str(case.get("split", "unknown"))
        expected = str(case["expected_result"])
        if expected not in {"吻合", "不一致"}:
            raise ValueError(f"Case {cid} has invalid expected_result: {expected!r}")

        bucket = split_stats.setdefault(
            split,
            {
                "total": 0,
                "error_total": 0,
                "detected": 0,
                "normal_total": 0,
                "false_positives": 0,
                "unverifiable": 0,
                "valid_schema": 0,
            },
        )
        bucket["total"] += 1

        pred = preds_by_id.get(cid)
        if pred is None:
            missing_predictions += 1
            pred_result = "无法核验"
            schema_ok = False
            schema_errors = ["missing prediction"]
        else:
            norm_pred, schema_ok, schema_errors = _normalize_record(pred)
            pred_result = str(norm_pred.get("结果", "无法核验"))
            if pred_result not in VALID_RESULTS:
                pred_result = "无法核验"

        if schema_ok:
            valid_schema += 1
            bucket["valid_schema"] += 1

        if pred_result == "无法核验":
            unverifiable_total += 1
            bucket["unverifiable"] += 1

        if expected == "不一致":
            error_total += 1
            bucket["error_total"] += 1
            if pred_result == "不一致":
                detected += 1
                bucket["detected"] += 1
            elif pred_result == "吻合":
                missed_consistent += 1
            else:
                unverifiable_error += 1
        else:
            normal_total += 1
            bucket["normal_total"] += 1
            if pred_result == "不一致":
                false_positives += 1
                bucket["false_positives"] += 1
            elif pred_result == "无法核验":
                unverifiable_normal += 1

        per_case.append(
            {
                "case_id": cid,
                "split": split,
                "expected": expected,
                "predicted": pred_result,
                "schema_ok": schema_ok,
                "schema_errors": schema_errors,
            }
        )

    split_summary: dict[str, Any] = {}
    for split, b in split_stats.items():
        verifiable_err = b["error_total"] - sum(
            1 for c in per_case if c["split"] == split and c["expected"] == "不一致" and c["predicted"] == "无法核验"
        )
        verifiable_norm = b["normal_total"] - sum(
            1 for c in per_case if c["split"] == split and c["expected"] == "吻合" and c["predicted"] == "无法核验"
        )
        split_summary[split] = {
            **b,
            "verifiable_error_cases": verifiable_err,
            "verifiable_normal_cases": verifiable_norm,
            "detection_rate": _rate(b["detected"], b["error_total"]),
            "verifiable_detection_rate": _rate(b["detected"], verifiable_err),
            "false_positive_rate": _rate(b["false_positives"], b["normal_total"]),
            "verifiable_false_positive_rate": _rate(b["false_positives"], verifiable_norm),
            "unverifiable_rate": _rate(b["unverifiable"], b["total"]),
            "schema_compliance_rate": _rate(b["valid_schema"], b["total"]),
        }

    verifiable_error_total = error_total - unverifiable_error
    verifiable_normal_total = normal_total - unverifiable_normal

    return {
        "summary": {
            "total_cases": total,
            "missing_predictions": missing_predictions,
            "valid_schema_count": valid_schema,
            "schema_compliance_rate": _rate(valid_schema, total),
            "error_cases": error_total,
            "verifiable_error_cases": verifiable_error_total,
            "detected_count": detected,
            "missed_as_consistent": missed_consistent,
            "unverifiable_on_error": unverifiable_error,
            "detection_rate": _rate(detected, error_total),
            "verifiable_detection_rate": _rate(detected, verifiable_error_total),
            "normal_cases": normal_total,
            "verifiable_normal_cases": verifiable_normal_total,
            "false_positive_count": false_positives,
            "unverifiable_on_normal": unverifiable_normal,
            "false_positive_rate": _rate(false_positives, normal_total),
            "verifiable_false_positive_rate": _rate(false_positives, verifiable_normal_total),
            "unverifiable_count": unverifiable_total,
            "unverifiable_rate": _rate(unverifiable_total, total),
        },
        "by_split": split_summary,
        "cases": per_case,
    }


def compare_runs(
    cases: list[dict[str, Any]],
    baseline_preds: Any,
    plugin_preds: Any,
) -> dict[str, Any]:
    """Compare two evaluation runs (e.g., plain Spark-X2.6 vs plugin-enabled Spark-X2.6)."""
    base_report = score_predictions(cases, baseline_preds)
    plug_report = score_predictions(cases, plugin_preds)
    b_sum = base_report["summary"]
    p_sum = plug_report["summary"]

    def _delta(key: str) -> float | None:
        if b_sum[key] is None or p_sum[key] is None:
            return None
        return round(p_sum[key] - b_sum[key], 4)

    return {
        "baseline": b_sum,
        "plugin": p_sum,
        "delta": {
            "detection_rate": _delta("detection_rate"),
            "false_positive_rate": _delta("false_positive_rate"),
            "unverifiable_rate": _delta("unverifiable_rate"),
            "schema_compliance_rate": _delta("schema_compliance_rate"),
        },
        "baseline_by_split": base_report["by_split"],
        "plugin_by_split": plug_report["by_split"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Score or hash-lock 对个数 benchmark files.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_eval = sub.add_parser("eval", help="Score a single prediction JSON file or directory.")
    p_eval.add_argument("--cases", required=True, help="Ground-truth cases JSON file.")
    p_eval.add_argument("--preds", help="Model predictions JSON file.")
    p_eval.add_argument("--preds-dir", help="Directory of <case_id>.json files (e.g. save_report exports).")

    p_cmp = sub.add_parser("compare", help="Compare baseline vs plugin prediction JSON files.")
    p_cmp.add_argument("--cases", required=True, help="Ground-truth cases JSON file.")
    p_cmp.add_argument("--baseline", required=True, help="Baseline predictions JSON file or directory.")
    p_cmp.add_argument("--plugin", required=True, help="Plugin predictions JSON file or directory.")

    p_hash = sub.add_parser("hash", help="Compute canonical SHA-256 lock hash for a JSON file.")
    p_hash.add_argument("file", help="Path to locked JSON file.")

    p_verify = sub.add_parser("verify-hash", help="Verify canonical SHA-256 lock hash.")
    p_verify.add_argument("file", help="Path to locked JSON file.")
    p_verify.add_argument("expected", help="Expected SHA-256 hex digest.")

    args = parser.parse_args()

    if args.command == "hash":
        print(canonical_sha256(args.file))
        return 0

    if args.command == "verify-hash":
        actual = canonical_sha256(args.file)
        ok = actual.lower() == args.expected.lower()
        print(json.dumps({"ok": ok, "actual": actual, "expected": args.expected}, ensure_ascii=False))
        return 0 if ok else 1

    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    if args.command == "eval":
        if args.preds_dir:
            preds = load_predictions_dir(args.preds_dir)
        elif args.preds:
            p = Path(args.preds)
            preds = load_predictions_dir(p) if p.is_dir() else json.loads(p.read_text(encoding="utf-8"))
        else:
            parser.error("eval requires --preds or --preds-dir")
        report = score_predictions(cases, preds)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    if args.command == "compare":
        def _load_any(target: str) -> Any:
            p = Path(target)
            return load_predictions_dir(p) if p.is_dir() else json.loads(p.read_text(encoding="utf-8"))

        base_preds = _load_any(args.baseline)
        plug_preds = _load_any(args.plugin)
        report = compare_runs(cases, base_preds, plug_preds)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
