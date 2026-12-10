from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDevice(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Device = cls.env["varyshop.pos.device"]
        cls.config = cls.env["pos.config"].search([], limit=1)

    def _beat(self, **extra):
        vals = {
            "device_key": "abcdef12-3456-7890",
            "name": "POKLADNA-BAR",
            "app_version": "1.2.0",
            "os_info": "Windows_NT 10.0.19045",
            "arch": "ia32",
            "rustdesk_id": "123 456 789",
            "config_id": self.config.id,
            "receipt_info": "Windows: POS-80",
            "problems": "",
        }
        vals.update(extra)
        return self.Device.heartbeat(vals)

    def test_register_and_update(self):
        self.assertEqual(self._beat(), {"command": False})
        device = self.Device.search([("device_key", "=", "abcdef12-3456-7890")])
        self.assertEqual(len(device), 1)
        self.assertEqual((device.name, device.arch, device.config_id), ("POKLADNA-BAR", "ia32", self.config))
        self.assertTrue(device.online)
        self._beat(app_version="1.2.1")
        self.assertEqual(self.Device.search_count([("device_key", "=", "abcdef12-3456-7890")]), 1)
        self.assertEqual(device.app_version, "1.2.1")

    def test_offline_after_three_minutes(self):
        self._beat()
        device = self.Device.search([("device_key", "=", "abcdef12-3456-7890")])
        later = fields.Datetime.now() + timedelta(minutes=4)
        with patch.object(fields.Datetime, "now", return_value=later):
            device.invalidate_recordset(["online"])
            self.assertFalse(device.online)
            self.assertNotIn(device, self.Device.search([("online", "=", True)]))
            self.assertIn(device, self.Device.search([("online", "=", False)]))

    def test_command_delivered_once_and_result(self):
        self._beat()
        device = self.Device.search([("device_key", "=", "abcdef12-3456-7890")])
        device.action_reload()
        self.assertEqual(device.command, "reload")
        self.assertEqual(self._beat(), {"command": "reload"})
        self.assertFalse(device.command)
        self.assertEqual(self._beat(command_result="reload: OK"), {"command": False})
        self.assertEqual(device.last_command_result, "reload: OK")

    def test_diagnostics_stored(self):
        self._beat()
        device = self.Device.search([("device_key", "=", "abcdef12-3456-7890")])
        device.action_request_diagnostics()
        self._beat()
        self._beat(diagnostics="Varyshop POS 1.2.0\n--- Log ---\n12:00 Start")
        self.assertIn("12:00 Start", device.diagnostics)
        self.assertTrue(device.diagnostics_at)

    def test_connect_link(self):
        self._beat()
        device = self.Device.search([("device_key", "=", "abcdef12-3456-7890")])
        action = device.action_connect()
        self.assertEqual(action["tag"], "varyshop_rustdesk_connect")
        self.assertEqual(action["params"]["url"], "rustdesk://connection/new/123456789")
        self._beat(rustdesk_id="")
        with self.assertRaises(UserError):
            device.action_connect()

    def test_bad_key_rejected(self):
        with self.assertRaises(UserError):
            self._beat(device_key="x")
