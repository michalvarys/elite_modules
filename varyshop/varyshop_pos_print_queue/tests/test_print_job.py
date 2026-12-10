import json
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPrintJob(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.config = cls.env["pos.config"].search([], limit=1)
        cls.config.varyshop_print_queue = True
        cls.queue_printer = cls.env["pos.printer"].create({
            "name": "Kuchyň",
            "printer_type": "varyshop_queue",
            "queue_address": "COM3",
        })
        cls.iot_printer = cls.env["pos.printer"].create({"name": "IoT", "printer_type": "iot"})
        cls.Job = cls.env["pos.print.job"]
        cls.payload = {"title": "New", "full": True, "table": "5", "lines": [{"qty": 2, "name": "Burger"}]}

    def _create(self, payload=None, printer=None):
        return self.Job.browse(self.Job.create_from_ui([{
            "printer_id": (printer or self.queue_printer).id,
            "config_id": self.config.id,
            "order_id": False,
            "payload": payload or self.payload,
            "source": "Petr · Android",
        }]))

    def test_create_from_ui(self):
        job = self._create()
        self.assertEqual(job.state, "pending")
        self.assertEqual(job.name, "Table 5 – New order")
        self.assertEqual(json.loads(job.payload)["lines"][0]["name"], "Burger")
        self.assertEqual(job.company_id, self.config.company_id)

    def test_only_queue_printers(self):
        with self.assertRaises(UserError):
            self._create(printer=self.iot_printer)

    def test_claim_once_and_report(self):
        first, second = self._create(), self._create({"title": "Cancelled", "table": "5", "lines": []})
        claimed = self.Job.claim([self.config.id], "Pokladna 1")
        self.assertEqual([c["id"] for c in claimed], [first.id, second.id])
        self.assertEqual(claimed[0]["address"], "COM3")
        self.assertEqual(claimed[0]["printer_name"], "Kuchyň")
        self.assertEqual(self.Job.claim([self.config.id], "Pokladna 2"), [], "a claimed job is not handed out twice")
        self.Job.report([{"id": first.id, "ok": True}, {"id": second.id, "ok": False, "error": "COM3: přístup odepřen"}])
        self.assertEqual(first.state, "done")
        self.assertTrue(first.printed_at)
        self.assertEqual(second.state, "pending", "a failed job is offered again")
        self.assertEqual(second.error, "COM3: přístup odepřen")
        self.assertEqual([c["id"] for c in self.Job.claim([self.config.id], "Pokladna 1")], [second.id])
        self.assertEqual(second.attempts, 2)

    def test_gives_up_after_max_attempts(self):
        job = self._create()
        job.sudo().attempts = 29
        self.Job.claim([self.config.id], "A")
        self.Job.report([{"id": job.id, "ok": False, "error": "x"}])
        self.assertEqual(job.state, "failed")
        job.action_print_again()
        self.assertEqual((job.state, job.attempts), ("pending", 0))

    def test_other_config_not_claimed(self):
        self._create()
        other = self.env["pos.config"].search([("id", "!=", self.config.id)], limit=1)
        if other:
            self.assertEqual(self.Job.claim([other.id], "A"), [])

    def test_stale_claim_and_expiry(self):
        stale, old = self._create(), self._create()
        self.Job.claim([self.config.id], "A", limit=1)
        later = fields.Datetime.now() + timedelta(minutes=3)
        with patch.object(fields.Datetime, "now", return_value=later):
            claimed = self.Job.claim([self.config.id], "B")
        self.assertEqual({c["id"] for c in claimed}, {stale.id, old.id}, "an unanswered claim is offered again")
        self.Job.report([{"id": stale.id, "ok": False}, {"id": old.id, "ok": False}])
        self.env.cr.execute(
            "UPDATE pos_print_job SET create_date = %s WHERE id = %s",
            (fields.Datetime.now() - timedelta(hours=3), old.id),
        )
        self.Job.invalidate_model()
        claimed = self.Job.claim([self.config.id], "A")
        self.assertEqual([c["id"] for c in claimed], [stale.id])
        self.assertEqual(old.state, "expired", "old tickets are not printed hours later")

    def test_printer_in_pos_data(self):
        fields_loaded = self.env["pos.printer"]._load_pos_data_fields(self.config.id)
        self.assertIn("printer_type", fields_loaded)
        self.assertIn("queue_address", fields_loaded)

    def test_queue_off_by_default(self):
        config = self.config.copy({"name": "Nová pokladna"})
        self.assertFalse(config.varyshop_print_queue, "installing the module or adding a POS must not turn the queue on")
        self.assertFalse(self.env["pos.config"].new({}).varyshop_print_queue)

    def test_queue_switch(self):
        settings = self.env["res.config.settings"].create({"pos_config_id": self.config.id})
        self.assertTrue(settings.pos_varyshop_print_queue)
        settings.pos_varyshop_print_queue = False
        settings.execute()
        self.assertFalse(self.config.varyshop_print_queue)

    def test_queue_off_no_jobs(self):
        job = self._create()
        self.config.varyshop_print_queue = False
        self.assertEqual(self.Job.claim([self.config.id], "A"), [], "a POS with the queue off hands out nothing")
        with self.assertRaises(UserError):
            self._create()
        self.config.varyshop_print_queue = True
        self.assertEqual([c["id"] for c in self.Job.claim([self.config.id], "A")], [job.id])
