from odoo.tests import tagged

from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged("post_install", "-at_install")
class TestFiscalClosing(TestPoSCommon):

    def setUp(self):
        super().setUp()
        self.config = self.basic_config
        self.drink = self.create_product("Drink", self.categ_basic, 121.0, tax_ids=self.taxes["tax21"].ids)
        self.snack = self.create_product("Snack", self.categ_basic, 242.0, tax_ids=self.taxes["tax21"].ids)
        eet = "eet_register" in self.env["pos.payment.method"]._fields

        def internal(name, journal):
            vals = {"name": name, "fiscal_report": False, "journal_id": journal.id,
                    "company_id": self.env.company.id}
            if journal.type == "bank":
                vals.update(receivable_account_id=self.pos_receivable_bank.id,
                            outstanding_account_id=self.outstanding_bank.id)
            if eet:
                vals["eet_register"] = False
            return self.env["pos.payment.method"].create(vals)

        cash_journal = self.env["account.journal"].create({"name": "Interní kasa", "type": "cash", "code": "IKAS"})
        self.cash_internal = internal("Hotově interní", cash_journal)
        self.bank_internal = internal("Kartou interní", self.company_data["default_journal_bank"])
        self.cash_pm1.nonfiscal_method_id = self.cash_internal
        self.bank_pm1.nonfiscal_method_id = self.bank_internal
        self.assertIn(self.cash_internal, self.config.payment_method_ids)
        self.open_new_session(opening_cash=100)
        self._create_orders([
            {"pos_order_lines_ui_args": [(self.drink, 1)], "payments": [(self.cash_pm1, 121)], "uuid": "f1"},
            {"pos_order_lines_ui_args": [(self.drink, 1)], "payments": [(self.cash_internal, 121)], "uuid": "f2"},
            {"pos_order_lines_ui_args": [(self.snack, 1)],
             "payments": [(self.bank_pm1, 121), (self.bank_internal, 121)], "uuid": "f3"},
        ])

    def test_closing_popup_merges_pairs(self):
        data = self.pos_session.get_closing_control_data()
        cash = data["default_cash_details"]
        self.assertEqual(cash["id"], self.cash_pm1.id)
        self.assertAlmostEqual(cash["amount"], 342)  # 100 opening + 121 fiscal + 121 non-fiscal
        self.assertAlmostEqual(cash["payment_amount"], 242)
        rows = {row["id"]: row for row in data["non_cash_payment_methods"]}
        self.assertNotIn(self.cash_internal.id, rows)
        self.assertNotIn(self.bank_internal.id, rows)
        self.assertAlmostEqual(rows[self.bank_pm1.id]["amount"], 242)
        self.assertEqual(rows[self.bank_pm1.id]["number"], 2)

    def test_counted_cash_of_both_closes_without_difference(self):
        self.assertTrue(self.pos_session.post_closing_cash_details(342)["successful"])
        self.assertAlmostEqual(self.pos_session.cash_register_balance_end_real, 221)
        self.pos_session.close_session_from_ui()
        self.assertEqual(self.pos_session.state, "closed")
        self.assertAlmostEqual(self.pos_session.cash_register_difference, 0)
        cash = self.pos_session.get_elite_closing_receipt()["cash"]
        self.assertAlmostEqual(cash["counted"], 342)
        self.assertAlmostEqual(cash["difference"], 0)

    def test_closing_receipt_merges_pairs(self):
        data = self.pos_session.get_elite_closing_receipt()
        self.assertEqual({p["name"]: p["total"] for p in data["payments"]},
                         {self.cash_pm1.name: 242, self.bank_pm1.name: 242})
        self.assertAlmostEqual(data["cash"]["expected"], 342)

    def test_fiscal_closing(self):
        data = self.pos_session.get_elite_fiscal_closing()
        self.assertTrue(data["fiscal"])
        self.assertEqual(data["orders"], 2)
        self.assertAlmostEqual(data["total"], 242)
        self.assertEqual({p["name"]: p["total"] for p in data["payments"]},
                         {self.cash_pm1.name: 121, self.bank_pm1.name: 121})
        self.assertAlmostEqual(data["cash"]["payments"], 121)
        self.assertAlmostEqual(data["cash"]["expected"], 221)
        self.assertEqual(len(data["vat"]), 1)
        self.assertAlmostEqual(data["vat"][0]["base"], 200)  # 100 + half of 200
        self.assertAlmostEqual(data["vat"][0]["tax"], 42)
        self.assertAlmostEqual(data["rounding"], 0)
        self.assertAlmostEqual(sum(c["total"] for c in data["categories"]), 242)

    def test_backend_print(self):
        action = self.pos_session.action_print_elite_fiscal_closing()
        self.assertEqual(action["tag"], "elite_pos_closing_receipt.print")
        self.assertTrue(action["params"]["context"]["elite_fiscal_closing"])
        self.assertNotIn("elite_fiscal_closing", self.pos_session.action_print_elite_closing_receipt()["params"]["context"])

        report = self.env["report.elite_pos_closing_receipt.report_closing_receipt"]
        fiscal = report.with_context(elite_fiscal_closing=True)._get_report_values(self.pos_session.ids)
        self.assertAlmostEqual(fiscal["receipts"][0][1]["total"], 242)
        self.assertAlmostEqual(report._get_report_values(self.pos_session.ids)["receipts"][0][1]["total"], 484)
        html = self.env["ir.actions.report"].with_context(elite_fiscal_closing=True)._render_qweb_html(
            "elite_pos_closing_receipt.report_closing_receipt", self.pos_session.ids)[0].decode()
        self.assertNotIn("Fiskální", html)
