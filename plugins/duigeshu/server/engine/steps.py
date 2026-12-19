"""CPU-only local steps adapter. Never serialize run_local's complete return to a model."""
import csv
from contextlib import nullcontext
import json
import math
import random
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

OK = "已在本机算好，请看页面"
DEFAULTS = {"min_steps": 10, "gap": 1}


def make_decoy(columns, days, seed):
    if list(columns) != ["time", "steps"] or type(days) is not int or not 1 <= days <= 31 or type(seed) is not int:
        raise ValueError("invalid synthetic configuration")
    rng = random.Random(seed)
    start = datetime(2025, 1, 1)
    return [{"time": (start + timedelta(minutes=i)).isoformat(timespec="minutes"),
             "steps": rng.choice([0, 0, 4, 12, 35, 70, 95])} for i in range(1440 * days)]


def model_request():
    return json.dumps({"task": "count(rows, params)", "params": {"min_steps": 10, "gap": 1},
                       "sample": make_decoy(["time", "steps"], 1, 42)},
                      separators=(",", ":")).encode("ascii")


def bounded_lines(stream):
    for _ in range(100002):
        line = stream.readline(129)
        if not line:
            return
        if len(line) > 128:
            raise ValueError
        yield line
    raise ValueError


def read_table(path):
    rows = []
    previous = None
    handle = nullcontext(path) if hasattr(path, "readline") else open(path, encoding="utf-8-sig", newline="")
    with handle as stream:
        reader = csv.reader(bounded_lines(stream), strict=True)
        if next(reader) not in (["time", "steps"], ["\ufefftime", "steps"]):
            raise ValueError
        for stamp, value in reader:
            now = datetime.fromisoformat(stamp)
            if (len(rows) >= 100000 or stamp not in (now.isoformat(timespec="minutes"), now.isoformat())
                    or now.tzinfo or now.second or now.microsecond or
                    (previous and now - previous != timedelta(minutes=1))
                    or not value.isascii() or not value.isdigit() or len(value) > 6):
                raise ValueError
            previous = now
            rows.append({"time": now.isoformat(timespec="minutes"), "steps": int(value)})
    if not rows:
        raise ValueError
    return rows


def _run(code, path, params, timeout, worker=None):
    try:
        options = DEFAULTS.copy()
        if params is not None:
            options.update(params)
        if (options.keys() != DEFAULTS.keys() or
                any(type(v) is not int or not 0 <= v <= 10000 for v in options.values())
                or type(code) is not str or len(code) > 8192):
            raise ValueError
        rows = read_table(path)
        days = len({r["time"][:10] for r in rows})
        payload = json.dumps([code, rows, options]).encode("ascii")
    except Exception:
        return "InputError:0", None
    try:
        script = Path(worker or Path(__file__).with_name("worker.py")).resolve()
        proc = subprocess.run([sys.executable, "-I", "-S", "-B", str(script)],
                              input=payload, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=min(timeout, 5), check=True)
        status, value = json.loads(proc.stdout)
        if status != "ok":
            if status in ("PolicyError", "SyntaxError", "RuntimeError", "LimitError") and type(value) is int and 0 <= value <= 8193:
                return f"{status}:{value}", None
            raise ValueError
        if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= 10**12:
            raise ValueError
        return OK, (value, days)
    except subprocess.TimeoutExpired:
        return "TimeoutError:0", None
    except Exception:
        return "WorkerError:0", None


def to_model(outcome):
    return outcome[0]


def to_page(outcome):
    result = outcome[1]
    return {"圈住的数": str(result[0]) if result else "",
            "出处": "本机分钟表", "算式": f"算法返回的有效总步数 ÷ {result[1]} 个观测日" if result else "",
            "结果": result[0] / result[1] if result else "无法核验",
            "可能的正当原因": ["首尾不足一天也按观测日计入"] if result else [outcome[0]],
            "建议": "核对有效步数规则与观测日覆盖情况" if result else "请在本机检查输入和算法"}


def run_local(code, csv_path, params=None, *, timeout=3, worker=None):
    outcome = _run(code, csv_path, params, timeout, worker)
    return {"to_model": to_model(outcome), "to_page": to_page(outcome)}
