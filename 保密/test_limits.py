import io
from pathlib import Path
import subprocess
import sys
import unittest
from steps import run_local, OK

HEADER = "time,steps\n"
DATA = HEADER + "2025-01-01T00:00,7\n2025-01-01T00:01,8\n"
TOTAL = "def count(rows, params):\n    return sum([r['steps'] for r in rows])"


class Boundaries(unittest.TestCase):
    def test_stream_and_explicit_worker(self):
        stream = io.StringIO("\ufeff" + DATA)
        result = run_local(TOTAL, stream, worker=Path(__file__).with_name("worker.py"))
        self.assertFalse(stream.closed)
        self.assertEqual(result["to_page"]["结果"], 15)
        self.assertEqual(result["to_model"], OK)

    def test_numeric_only(self):
        for expr, err in [("sum([rows, rows])", "PolicyError:2"),
                          ("sum([rows], [])", "RuntimeError:2")]:
            result = run_local("def count(rows, params):\n    return " + expr, io.StringIO(DATA))
            self.assertEqual(result["to_model"], err)

    def test_input_line(self):
        stream = io.StringIO(HEADER + "0" * 256)
        self.assertEqual(run_local(TOTAL, stream)["to_model"], "InputError:0")
        self.assertEqual(stream.tell(), len(HEADER) + 129)

    def test_preflight_failure(self):
        import worker
        from unittest.mock import patch
        with patch.object(worker, "cap_memory", side_effect=worker.LimitError):
            with self.assertRaises(worker.LimitError):
                worker.main()

    def test_process_cap(self):
        script = """import worker
worker.cap_memory()
try:
    data = bytearray(193 * 1024 * 1024)
except MemoryError:
    print('capped')
"""
        check = subprocess.run([sys.executable, "-B", "-S", "-E", "-c", script],
                               cwd=Path(__file__).resolve().parent,
                               capture_output=True, timeout=5)
        self.assertEqual(check.stdout.strip(), b"capped")
