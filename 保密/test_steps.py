import io
import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from demo import write_csv, CODE
from steps import make_decoy, model_request, run_local, OK

SUM = "def count(rows, params):\n    return sum([r['steps'] for r in rows])"


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "private-85673.csv"
        self.data([85673, 20, 0, 30])

    def data(self, values):
        rows = make_decoy(["time", "steps"], 1, 77)[:len(values)]
        for row, n in zip(rows, values):
            row["steps"] = n
        write_csv(self.path, rows)

    def run_code(self, code, **kw):
        return run_local(code, self.path, **kw)

    def test_boundary(self):
        requests = []
        answers = []
        for values in ([85673, 20], [93271, 30, 90001]):
            self.data(values)
            requests.append(model_request())
            result = self.run_code(SUM)
            answers.append(result["to_model"])
            self.assertEqual(result["to_page"]["结果"], sum(values))
            self.assertEqual(len(result["to_page"]), 6)
        self.assertEqual(requests[0], requests[1])
        self.assertEqual(answers, [OK, OK])
        self.assertEqual(set(json.loads(requests[0])), {"task", "params", "sample"})
        for n in [85673, 93271, 90001]:
            self.assertNotIn(str(n).encode(), requests[0])

    def test_minutes(self):
        rows = make_decoy(["time", "steps"], 2, 99)
        self.assertEqual(len(rows), 2880)
        self.assertEqual(rows[-1]["time"], "2025-01-02T23:59")
        write_csv(self.path, rows)
        self.assertEqual(self.run_code(SUM)["to_page"]["结果"], sum(r["steps"] for r in rows)/2)

    def test_offline(self):
        self.data([12, 0, 32, 60])
        with patch.object(socket, "socket", side_effect=AssertionError):
            for m, gap, expected in [(10, 1, 104), (10, 0, 92), (40, 1, 0)]:
                result = self.run_code(CODE, params={"min_steps": m, "gap": gap})
                self.assertEqual(result["to_page"]["结果"], expected)

    def test_rejected(self):
        for stmt in ["print(rows)", "import os", "return rows.__class__", "return _x",
                     "return open('steps')", "return eval('steps')", "raise Exception(rows)",
                     "return [r for r in rows if False or open('steps')]"]:
            with self.subTest(stmt=stmt):
                model = self.run_code("def count(rows, params):\n    " + stmt)["to_model"]
                self.assertRegex(model, r"^PolicyError:[0-9]+$")

    def test_name(self):
        self.assertEqual(self.run_code(SUM.replace("count", "count85673"))["to_model"], "PolicyError:1")

    def test_error(self):
        for expr in ["params[rows[0]['steps']]", "1 / 0"]:
            result = self.run_code("def count(rows, params):\n    return " + expr)
            self.assertEqual(result["to_model"], "RuntimeError:2")
            self.assertNotIn("85673", str(result))

    def test_huge(self):
        result = self.run_code("def count(rows, params):\n    return sum(range(999999999))")
        self.assertRegex(result["to_model"], "^LimitError:")

    def test_sum_numbers_only(self):
        code = """def count(rows, params):
    a = sorted(range(1000))
    return len(sum([a for i in range(310)], []))
"""
        self.assertEqual(self.run_code(code)["to_model"], "RuntimeError:3")
        code = "def count(rows, params):\n    return len(sum([rows, rows]))"
        self.assertEqual(self.run_code(code)["to_model"], "PolicyError:2")

    def test_stream(self):
        text = "time,steps\n2025-01-01T00:00,7\n2025-01-01T00:01,8\n"
        self.assertEqual(run_local(SUM, io.StringIO(text))["to_page"]["结果"], 15)

    def test_timeout(self):
        code = "def count(rows, params):\n    for i in range(100000):\n        for j in range(100000):\n            x = i+j\n    return 1"
        self.assertEqual(self.run_code(code, timeout=0.05)["to_model"], "TimeoutError:0")

    def test_bad_csv(self):
        for text in ["time,steps,name", "time,steps", "time,steps\n2025-01-01T00:00,-1",
                     "time,steps\n2025-01-01T00:00,1\n2025-01-01T00:02,2"]:
            self.path.write_text(text, encoding="utf8")
            self.assertEqual(self.run_code(SUM)["to_model"], "InputError:0")

    def test_other_algorithm(self):
        code = """def count(rows, params):
    vals = sorted([r['steps'] for r in rows])
    return max(vals) - min(vals) + len(vals)
"""
        self.assertEqual(self.run_code(code)["to_page"]["结果"], 85677)


if __name__ == "__main__":
    unittest.main()
