from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestEetFiscal(TransactionCase):

    def setUp(self):
        super().setUp()
        self.journal = self.env["account.journal"].create({"name": "Banka EET", "type": "bank", "code": "TEETB"})
        self.method = self.env["pos.payment.method"].create({"name": "Karta EET", "journal_id": self.journal.id})

    def test_eet_method_is_fiscal(self):
        self.assertTrue(self.method.eet_register)
        self.assertTrue(self.method.fiscal_report)
        with self.assertRaises(ValidationError):
            self.method.fiscal_report = False

    def test_non_eet_method_can_be_non_fiscal(self):
        self.method.write({"eet_register": False, "fiscal_report": False})
        self.assertFalse(self.method.fiscal_report)

    def test_switching_eet_on_makes_fiscal(self):
        self.method.write({"eet_register": False, "fiscal_report": False})
        self.method.eet_register = True
        self.assertTrue(self.method.fiscal_report)

    def test_internal_alternative(self):
        internal = self.env["pos.payment.method"].with_context(
            default_fiscal_report=False, default_eet_register=False).create(
            {"name": "Karta interní", "journal_id": self.journal.id})
        self.method.nonfiscal_method_id = internal
        self.assertFalse(internal.fiscal_report)
        self.assertFalse(internal.eet_register)


from datetime import timedelta
from unittest.mock import patch

from odoo import fields

from odoo.addons.elite_eet.eet import paths
from odoo.addons.elite_eet.tests.common import p12_b64
from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged("post_install", "-at_install")
class TestFiscalMatchesEet(TestPoSCommon):
    """With EET running, the fiscal report shows exactly what went to EET."""

    def setUp(self):
        super().setUp()
        self.config = self.basic_config
        self.drink = self.create_product("Drink", self.categ_basic, 121.0, tax_ids=self.taxes["tax21"].ids)
        self.internal = self.env["pos.payment.method"].create({
            "name": "Hotovost interní",
            "fiscal_report": False,
            "eet_register": False,
            "journal_id": self.company_data["default_journal_bank"].id,
            "receivable_account_id": self.pos_receivable_bank.id,
            "outstanding_account_id": self.outstanding_bank.id,
        })
        # fiscal but not registered in EET (e.g. a transfer): with EET running it must not count
        self.fiscal_only = self.env["pos.payment.method"].create({
            "name": "Fiskální mimo EET",
            "fiscal_report": True,
            "eet_register": False,
            "journal_id": self.company_data["default_journal_bank"].id,
            "receivable_account_id": self.pos_receivable_bank.id,
            "outstanding_account_id": self.outstanding_bank.id,
        })
        self.config.payment_method_ids = [(4, self.internal.id), (4, self.fiscal_only.id)]
        self.env["elite.eet.device"].create({
            "pos_config_id": self.config.id,
            "eic": "CZ00000019",
            "id_jednotky": "303",
            "start_datetime": fields.Datetime.now() - timedelta(days=1),
            "certificate_file": p12_b64("CZ00000019"),
            "certificate_password": paths.TEST_P12_PASSWORD.decode(),
            "active_eet": True,
        })
        patcher = patch.object(type(self.env["elite.eet.sale"]), "_eet_send_after_commit",
                               lambda sale, first_send=None: None)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.open_new_session()

    def order(self, qty, payments, refunded=None):
        data = self.create_ui_order_data([(self.drink, qty)], payments=payments)
        if refunded:
            data["lines"][0][2]["refunded_orderline_id"] = refunded.lines[0].id
        result = self.env["pos.order"].sync_from_ui([data])
        return self.env["pos.order"].browse(result["pos.order"][0]["id"])

    def test_report_equals_eet(self):
        a = self.order(1, [(self.internal, 121)])
        b = self.order(1, [(self.cash_pm1, 121)])
        c = self.order(1, [(self.cash_pm1, 121)])
        self.order(-1, [(self.cash_pm1, -121)], a)      # non-fiscal order refunded with fiscal cash
        self.order(-1, [(self.internal, -121)], b)      # EET order refunded with non-fiscal cash
        self.order(1, [(self.fiscal_only, 121)])        # fiscal method outside EET
        self.order(2, [(self.cash_pm1, 100), (self.internal, 142)])
        orders = self.env["pos.order"].search([("session_id", "=", self.config.current_session_id.id)])
        eet_total = sum(orders.eet_sale_ids.mapped("celk_trzba"))
        self.assertEqual(eet_total, 121 + 100)  # c + mixed order's registered part; refunds net to 0
        day = fields.Date.context_today(self.config)
        report = self.config.get_elite_fiscal_report(day.year, day.month)
        self.assertAlmostEqual(report["total"], eet_total)
        for order in orders:
            self.assertAlmostEqual(order._elite_fiscal_total(), sum(order.eet_sale_ids.mapped("celk_trzba")),
                                   msg=order.name)
        self.assertTrue(c.eet_sale_id)

    def test_fiscal_closing_equals_eet(self):
        if "get_elite_fiscal_closing" not in self.env["pos.session"]:
            return
        a = self.order(1, [(self.internal, 121)])
        self.order(-1, [(self.cash_pm1, -121)], a)
        b = self.order(1, [(self.cash_pm1, 121)])
        self.order(-1, [(self.internal, -121)], b)
        session = self.config.current_session_id
        data = session.get_elite_fiscal_closing()
        self.assertEqual(data["total"], 0)
        self.assertEqual(data["payments"], [])
