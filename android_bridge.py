import time
from xml.etree import ElementTree

import uiautomator2 as u2


class AndroidBridge:
    def __init__(self, serial, package, input_id, send_id, reply_id, timeout=60, settle=1.2):
        if not serial or not serial.strip():
            raise ValueError("An Android device serial is required")
        self.device = u2.connect(serial)
        self.package = package
        self.input = self.device(packageName=package, resourceId=input_id)
        self.send = self.device(packageName=package, resourceId=send_id)
        self.reply_id = reply_id
        self.timeout = timeout
        self.settle = settle

    def _check_package(self):
        if self.device.app_current().get("package") != self.package:
            raise RuntimeError("Interview app is not in the foreground")

    def _replies(self):
        root = ElementTree.fromstring(self.device.dump_hierarchy())
        if not any(node.get("package") == self.package for node in root.iter("node")):
            raise RuntimeError("Interview app is missing from the Android UI tree")
        return [
            node.get("text", "").strip()
            for node in root.iter("node")
            if node.get("package") == self.package and node.get("resource-id") == self.reply_id
        ]

    def ask(self, prompt: str) -> str:
        self._check_package()
        old = self._replies()
        self._check_package()
        if self.input.set_text(prompt, timeout=0) is False or self.input.get_text(timeout=0) != prompt:
            raise RuntimeError("Could not verify the interview input")
        self._check_package()
        self.send.click(timeout=0)

        deadline = time.monotonic() + self.timeout
        candidate = None
        since = 0.0
        while time.monotonic() < deadline:
            self._check_package()
            replies = self._replies()
            latest = replies[-1] if replies else ""
            now = time.monotonic()
            if now >= deadline:
                break
            # Scrolling can expose an older reply as the last visible node.
            if not latest or replies.count(latest) <= old.count(latest):
                candidate = None
            else:
                if candidate != latest:
                    candidate = latest
                    since = now
                if now - since >= self.settle:
                    return latest
            time.sleep(min(0.2, deadline - now))
        raise TimeoutError("No stable new interview reply before timeout")
