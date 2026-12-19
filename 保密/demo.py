import csv
import json
import tempfile
from pathlib import Path
from steps import make_decoy, run_local

# Example model response. Only bouts with at least two active minutes count.
CODE = """def count(rows, params):
    total = 0
    pending = 0
    idle = 0
    for row in rows:
        n = row['steps']
        if n >= params['min_steps']:
            if pending > 0:
                total += pending + n
                pending = -1
            else:
                if pending == -1:
                    total += n
                else:
                    pending = n
            idle = 0
        else:
            idle += 1
            if idle > params['gap']:
                pending = 0
    return total
"""


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["time", "steps"])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "demo.csv"
        write_csv(path, make_decoy(["time", "steps"], 2, 73))
        for options in ({"min_steps": 10}, {"min_steps": 40}, {"min_steps": 40, "gap": 0}):
            result = run_local(CODE, path, options)
            print("MODEL", result["to_model"])
            print("LOCAL ONLY", json.dumps([options, result["to_page"]], ensure_ascii=False))
