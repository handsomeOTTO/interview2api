import unittest
from unittest.mock import Mock, patch

from android_bridge import AndroidBridge


def screen(*replies):
    nodes = "".join(
        f'<node package="demo" resource-id="demo:id/reply" text="{text}"/>'
        for text in replies
    )
    return f"""<hierarchy>{nodes}
        <node package="other" resource-id="demo:id/reply" text="其他应用"/>
        <node package="demo" resource-id="demo:id/question" text="提问"/>
    </hierarchy>"""


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.device = Mock()
        self.device.app_current.return_value = {"package": "demo"}
        self.field, self.button = Mock(), Mock()
        self.field.get_text.return_value = "提问"
        self.device.side_effect = self.select
        with patch("android_bridge.u2.connect", return_value=self.device) as connect:
            self.bridge = AndroidBridge("usb1", "demo", "demo:id/input", "demo:id/send",
                                        "demo:id/reply", timeout=2, settle=0.3)
            connect.assert_called_once_with("usb1")
        self.clock = self.enterContext(patch("android_bridge.time"))
        self.clock.monotonic.return_value = 0
        self.clock.sleep.side_effect = self.advance

    def select(self, *, packageName, resourceId):
        self.assertEqual(packageName, "demo")
        return {"demo:id/input": self.field, "demo:id/send": self.button}[resourceId]

    def advance(self, seconds):
        self.clock.monotonic.return_value += seconds

    def test_waits_for_stable_reply(self):
        self.device.dump_hierarchy.side_effect = [
            screen("旧"), screen("旧"), screen("旧", "答"), screen("旧", "答"),
            screen(""), screen("答"), screen("答案"), screen("答案"), screen("答案"),
        ]
        self.assertEqual(self.bridge.ask("提问"), "答案")
        self.field.set_text.assert_called_once_with("提问", timeout=0)
        self.button.click.assert_called_once_with(timeout=0)
        self.assertEqual(self.device.dump_hierarchy.call_count, 9)

    def test_duplicate_in_new_node(self):
        self.device.dump_hierarchy.side_effect = [screen("旧")] + [screen("旧", "旧")] * 3
        self.assertEqual(self.bridge.ask("提问"), "旧")

    def test_old_reply_times_out_without_resending(self):
        self.device.dump_hierarchy.return_value = screen("旧")
        with self.assertRaises(TimeoutError):
            self.bridge.ask("提问")
        self.button.click.assert_called_once()

    def test_wrong_package_blocks_input(self):
        self.device.app_current.return_value = {"package": "other"}
        with self.assertRaises(RuntimeError):
            self.bridge.ask("提问")
        self.field.set_text.assert_not_called()
        self.button.click.assert_not_called()

    def test_missing_baseline_blocks_input(self):
        self.device.dump_hierarchy.return_value = "<hierarchy/>"
        with self.assertRaises(RuntimeError):
            self.bridge.ask("提问")
        self.field.set_text.assert_not_called()

    def test_switch_before_click(self):
        self.device.dump_hierarchy.return_value = screen()
        self.device.app_current.side_effect = [{"package": "demo"}] * 2 + [{"package": "other"}]
        with self.assertRaises(RuntimeError):
            self.bridge.ask("提问")
        self.button.click.assert_not_called()

    def test_incomplete_input_blocks_send(self):
        self.device.dump_hierarchy.return_value = screen()
        self.field.get_text.return_value = "提"
        with self.assertRaises(RuntimeError):
            self.bridge.ask("提问")
        self.button.click.assert_not_called()
