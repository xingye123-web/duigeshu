"""Capture both model-facing calls at a real loopback HTTP receiver."""
import http.client
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from demo import write_csv
from steps import make_decoy, model_request, run_local


class Wire(unittest.TestCase):
    def test_round_trip(self):
        log = []

        class Receiver(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers['Content-Length']))
                log.append((self.requestline, tuple(self.headers.items()), body))
                reply = b"def count(rows, params):\n    return sum([r['steps'] for r in rows])" if self.path == "/generate" else b"ok"
                self.send_response(200)
                self.end_headers()
                self.wfile.write(reply)

        with HTTPServer(("127.0.0.1", 0), Receiver) as server, tempfile.TemporaryDirectory() as folder:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def post(path, data):
                connection = http.client.HTTPConnection(*server.server_address, timeout=4)
                try:
                    connection.request("POST", path, data, {"Content-Type": "application/json"})
                    return connection.getresponse().read().decode()
                finally:
                    connection.close()

            try:
                for marker in [85673, 93271]:
                    file = Path(folder) / f"{marker}.csv"
                    write_csv(file, [{"time": "2025-02-01T00:00", "steps": marker}])
                    code = post("/generate", model_request())
                    result = run_local(code, file)
                    self.assertEqual(result["to_page"]["结果"], marker)
                    post("/tool", json.dumps({"message": result["to_model"]}).encode())
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(len(log), 4)
        self.assertEqual(log[:2], log[2:])
        self.assertEqual(json.loads(log[0][2]), {"task": "count(rows, params)",
                          "params": {"min_steps": 10, "gap": 1},
                          "sample": make_decoy(["time", "steps"], 1, 42)})
        self.assertEqual(json.loads(log[1][2]), {"message": "已在本机算好，请看页面"})
        for marker in ["85673", "93271", "to_page"]:
            self.assertNotIn(marker, repr(log))
