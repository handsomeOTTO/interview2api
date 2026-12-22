import json
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import Mock

from server import MODEL, make_server


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.bridge = Mock()
        self.server = make_server(self.bridge, "local-test", 0)
        worker = threading.Thread(target=self.server.serve_forever, args=(0.01,))
        worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(self.server.shutdown)
        self.payload = {"model": MODEL, "messages": [
            {"role": "assistant", "content": "有什么要问的？"},
            {"role": "user", "content": "加班吗？"},
        ]}

    def post(self, key="local-test"):
        conn = HTTPConnection(*self.server.server_address, timeout=3)
        self.addCleanup(conn.close)
        conn.request("POST", "/v1/chat/completions", json.dumps(self.payload).encode(),
                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, json.loads(response.read())

    def test_only_last_turn_is_submitted(self):
        self.bridge.ask.return_value = "我们的工时很有弹性。"
        status, data = self.post()
        self.assertEqual(status, 200)
        self.bridge.ask.assert_called_once_with("加班吗？")
        self.assertEqual(data["choices"][0]["message"],
                         {"role": "assistant", "content": self.bridge.ask.return_value})

    def test_reject_before_touching_device(self):
        self.assertEqual(self.post("bad")[0], 401)
        self.payload["stream"] = True
        self.assertEqual(self.post()[0], 400)
        self.payload = {"model": MODEL, "messages": []}
        self.assertEqual(self.post()[0], 400)
        self.bridge.ask.assert_not_called()

    def test_busy(self):
        with self.server.busy:
            self.assertEqual(self.post()[0], 429)
        self.bridge.ask.assert_not_called()

    def test_release_on_failure_without_retry(self):
        self.bridge.ask.side_effect = [TimeoutError(), RuntimeError("private data"), "OK"]
        self.assertEqual(self.post()[0], 504)
        status, data = self.post()
        self.assertEqual(status, 502)
        self.assertNotIn("private data", str(data))
        self.assertEqual(self.post()[0], 200)
        self.assertEqual(self.bridge.ask.call_count, 3)
