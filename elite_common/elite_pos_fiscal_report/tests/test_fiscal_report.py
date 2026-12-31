from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import new_test_user, tagged

from odoo.addons.point_of_sale.tests.common import TestPoSCommon


@tagged("post_install", "-at_install")
class TestFiscalReport(TestPoSCommon):

    def setUp(self):
        super().setUp()
        self.config = self.basic_config
        self.drink = self.create_product("Drink", self.categ_basic, 121.0, tax_ids=self.taxes["tax21"].ids)
        self.food = self.create_product("Food", self.categ_basic, 110.0, tax_ids=self.taxes["tax10"].ids)
        vals = {
            "name": "Interní",
            "fiscal_report": False,
            "journal_id": self.company_data["default_journal_bank"].id,
            "receivable_account_id": self.pos_receivable_bank.id,
            "outstanding_account_id": self.outstanding_bank.id,
            "company_id": self.env.company.id,
        }
        if "eet_register" in self.env["pos.payment.method"]._fields:  # EET module installed
            vals["eet_register"] = False
        self.internal = self.env["pos.payment.method"].create(vals)
        self.bank_pm1.nonfiscal_method_id = self.internal
        self.open_new_session()
        self.orders = self._create_orders([
            {"pos_order_lines_ui_args": [(self.drink, 1)], "payments": [(self.cash_pm1, 121)], "uuid": "o1"},
            {"pos_order_lines_ui_args": [(self.food, 1)], "payments": [(self.bank_pm1, 110)], "uuid": "o2"},
            {"pos_order_lines_ui_args": [(self.drink, 1), (self.food, 1)], "payments": [(self.internal, 231)],
             "uuid": "o3"},
            {"pos_order_lines_ui_args": [(self.drink, 2)],
             "payments": [(self.bank_pm1, 121), (self.internal, 121)], "uuid": "o4"},
            {"pos_order_lines_ui_args": [(self.drink, -1)], "payments": [(self.cash_pm1, -121)], "uuid": "o5"},
        ])

    def report(self, user=None, months_back=0):
        day = fields.Date.context_today(self.config) - relativedelta(months=months_back)
        config = self.config.with_user(user) if user else self.config
        return config.get_elite_fiscal_report(day.year, day.month)

    def test_vat_breakdown(self):
        data = self.report()
        vat = {row["rate"]: row for row in data["vat"]}
        self.assertEqual(sorted(vat), [10.0, 21.0])
        # 21 %: order 1 (100) + half of order 4 (200 / 2) - refund (100); internal order 3 left out
        self.assertAlmostEqual(vat[21.0]["base"], 100)
        self.assertAlmostEqual(vat[21.0]["tax"], 21)
        self.assertAlmostEqual(vat[21.0]["total"], 121)
        self.assertAlmostEqual(vat[10.0]["base"], 100)
        self.assertAlmostEqual(vat[10.0]["tax"], 10)
        self.assertAlmostEqual(data["base"], 200)
        self.assertAlmostEqual(data["tax"], 31)
        self.assertAlmostEqual(data["total"], 231)
        self.assertAlmostEqual(data["rounding"], 0)
        self.assertEqual(data["orders"], 4)

    def test_session_ratio(self):
        ratio = self.env["pos.session"].get_elite_fiscal_ratio(self.config.current_session_id.id)
        # fiscal: 121 + 110 + 121 - 121 refund; non-fiscal: 231 + 121
        self.assertEqual(ratio, {"fiscal": 231.0, "nonfiscal": 352.0})

    def test_payments_exclude_internal(self):
        data = self.report()
        payments = {row["name"]: row["total"] for row in data["payments"]}
        # cash 121 - 121 refund nets to zero and is not listed
        self.assertEqual(payments, {self.bank_pm1.name: 231})
        self.assertEqual(data["tills"], [{"name": self.config.name, "total": 231}])

    def test_daily(self):
        day = fields.Date.context_today(self.config)
        data = self.config.get_elite_fiscal_report(day.year, day.month, True)
        # only days with sales
        self.assertEqual([d["date"] for d in data["days"]], [fields.Date.to_string(day)])
        today = data["days"][0]
        self.assertAlmostEqual(today["total"], 231)
        self.assertEqual(today["orders"], 4)
        self.assertEqual([v["rate"] for v in today["vat"]], [10.0, 21.0])
        # by method: cash 121 - 121 refund nets to nothing; card = order 2 + fiscal half of order 4
        payments = {p["name"]: p for p in today["payments"]}
        self.assertEqual(list(payments), [self.bank_pm1.name])
        card = payments[self.bank_pm1.name]
        self.assertAlmostEqual(card["total"], 231)
        self.assertEqual({v["rate"]: v["total"] for v in card["vat"]}, {10.0: 110, 21.0: 121})
        self.assertAlmostEqual(card["rounding"], 0)
        self.orders["o1"].date_order = fields.Datetime.now() - relativedelta(days=1)
        data = self.config.get_elite_fiscal_report(day.year, day.month, True)
        if day.day > 1:  # yesterday is still this month
            self.assertEqual(len(data["days"]), 2)
            for key in ("base", "tax", "total"):
                self.assertAlmostEqual(sum(d[key] for d in data["days"]), data[key])
        self.assertFalse(self.config.get_elite_fiscal_report(day.year, day.month)["days"])

    def test_other_month(self):
        self.orders["o1"].date_order = fields.Datetime.now() - relativedelta(months=1)
        self.assertAlmostEqual(self.report()["total"], 110)
        last_month = self.report(months_back=1)
        self.assertAlmostEqual(last_month["total"], 121)
        self.assertEqual([row["rate"] for row in last_month["vat"]], [21.0])

    def test_cashier_can_print(self):
        cashier = new_test_user(
            self.env, login="elite_fiscal_cashier", groups="base.group_user,point_of_sale.group_pos_user",
            company_id=self.company.id, company_ids=self.company.ids,
        )
        self.assertAlmostEqual(self.report(user=cashier)["total"], 231)

    def test_user_without_pos_access_is_refused(self):
        stranger = new_test_user(
            self.env, login="elite_fiscal_stranger", groups="base.group_user",
            company_id=self.company.id, company_ids=self.company.ids,
        )
        with self.assertRaises(AccessError):
            self.report(user=stranger)

    def test_alternative_added_to_till(self):
        self.assertIn(self.internal, self.config.payment_method_ids)
        fields_loaded = self.env["pos.payment.method"]._load_pos_data_fields(self.config.id)
        self.assertIn("fiscal_report", fields_loaded)
        self.assertIn("nonfiscal_method_id", fields_loaded)

    def test_defaults(self):
        self.assertTrue(self.cash_pm1.fiscal_report)
        self.assertFalse(self.pay_later_pm.fiscal_report)

    def test_constraints(self):
        # methods of a till with an open session cannot be changed (Odoo), so use free ones
        fiscal, other = self.bank_pm1.copy({"name": "Karta 2"}), self.bank_pm1.copy({"name": "Karta 3"})
        internal = self.internal.copy({"name": "Interní 2"})
        with self.assertRaises(ValidationError):
            fiscal.nonfiscal_method_id = other  # alternative must be non-fiscal
        with self.assertRaises(ValidationError):
            internal.nonfiscal_method_id = internal
        fiscal.nonfiscal_method_id = internal
        with self.assertRaises(ValidationError):
            internal.fiscal_report = True  # it is an alternative
        with self.assertRaises(ValidationError):
            fiscal.fiscal_report = False  # a non-fiscal method cannot have an alternative
        with self.assertRaises(ValidationError):
            internal.nonfiscal_method_id = self.internal.copy({"name": "Interní 3"})

    def test_backend_pdf(self):
        today = fields.Date.context_today(self.config)
        wizard = self.env["elite.pos.fiscal.report.wizard"].create({
            "company_id": self.company.id, "month": str(today.month), "year": str(today.year),
        })
        self.company.write({"street": "Tržní 1", "zip": "357 33", "city": "Loket", "company_registry": "12345678",
                            "vat": "CZ12345678"})
        action = wizard.action_print()
        self.assertEqual(action["type"], "ir.actions.report")
        self.assertEqual(action["report_name"], "elite_pos_fiscal_report.report_fiscal")
        html = self.env["ir.actions.report"]._render_qweb_html(
            "elite_pos_fiscal_report.report_fiscal", wizard.ids)[0].decode()
        self.assertIn("Rozpis DPH", html)
        self.assertIn("231,00", html.replace("\xa0", " ").replace(".", ","))
        self.assertIn("21 %", html)
        for text in ("Tržní 1", "Loket", "12345678", "CZ12345678", "Report prodejů"):
            self.assertIn(text, html)
        self.assertNotIn("Po dnech", html)
        report = self.env["ir.actions.report"]._get_report("elite_pos_fiscal_report.report_fiscal")
        header, footer = report._prepare_html(html)[2:4]
        self.assertNotIn("Company ID:", header)
        self.assertIn("Prodejní systém Varyshop POS - varyshop.cz/pos - info@varyshop.cz - Varyshop LLC - "
                      "B20250061914", footer)
        self.assertIn('src="data:image/png;base64,', footer)
        self.assertNotIn('alt="Varyshop"', html)

    def test_branch_without_company_id_shows_parent(self):
        parent = self.env["res.company"].create({"name": "Mateřská s.r.o.", "street": "Hlavní 5", "zip": "357 33",
                                                 "city": "Loket", "company_registry": "87654321", "vat": "CZ87654321"})
        branch = self.env["res.company"].create({"name": "Provozovna Loket", "parent_id": parent.id,
                                                 "street": "Tržní 1", "zip": "357 33", "city": "Loket"})
        self.env.user.company_ids = [(4, parent.id), (4, branch.id)]
        today = fields.Date.context_today(self.config)
        data = self.env["pos.config"]._elite_fiscal_report(branch, today.year, today.month)
        self.assertEqual((data["company"], data["branch"], data["company_registry"], data["vat_number"]),
                         ("Mateřská s.r.o.", "Provozovna Loket, Tržní 1, 357 33 Loket", "87654321", "CZ87654321"))
        self.assertEqual(data["address"], ["Hlavní 5", "357 33 Loket"])
        wizard = self.env["elite.pos.fiscal.report.wizard"].create({
            "company_id": branch.id, "month": str(today.month), "year": str(today.year)})
        html = self.env["ir.actions.report"]._render_qweb_html(
            "elite_pos_fiscal_report.report_fiscal", wizard.ids)[0].decode()
        for text in ("Mateřská s.r.o.", "Hlavní 5", "87654321", "Provozovna: Provozovna Loket, Tržní 1, 357 33 Loket"):
            self.assertIn(text, html)
        # a branch with its own company ID heads the report itself
        branch.company_registry = "11223344"
        data = self.env["pos.config"]._elite_fiscal_report(branch, today.year, today.month)
        self.assertEqual((data["company"], data["branch"], data["company_registry"]),
                         ("Provozovna Loket", "", "11223344"))

    def test_czech_vat_label(self):
        self.assertEqual(self.env.ref("base.cz").vat_label, "DIČ")

    def test_header_margin(self):
        report = self.env["report.elite_pos_fiscal_report.report_fiscal"]
        company = self.env["res.company"].create({"name": "Malá firma"})
        self.assertIsNone(report._elite_header_mm(company))
        company.write({"logo": self.env.company.logo or False, "street": "Ulice 1", "street2": "Patro 2", "zip": "123 45",
                       "city": "Město", "country_id": self.env.ref("base.cz").id, "company_registry": "12345678",
                       "vat": "CZ12345678"})
        company.logo = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGD4DwABBAEAwS2OUAAAAABJRU5ErkJggg=="
        self.assertGreater(report._elite_header_mm(company), company.paperformat_id.margin_top)

    def test_backend_pdf_daily(self):
        today = fields.Date.context_today(self.config)
        wizard = self.env["elite.pos.fiscal.report.wizard"].create({
            "company_id": self.company.id, "month": str(today.month), "year": str(today.year), "daily": True,
        })
        html = self.env["ir.actions.report"]._render_qweb_html(
            "elite_pos_fiscal_report.report_fiscal", wizard.ids)[0].decode()
        self.assertIn("Po dnech podle způsobu platby", html)
        self.assertIn("Celkem %s" % self.bank_pm1.name, html)

    def test_backend_defaults_to_last_month(self):
        wizard = self.env["elite.pos.fiscal.report.wizard"].create({})
        last_month = fields.Date.context_today(wizard) - relativedelta(months=1)
        self.assertEqual((wizard.year, wizard.month), (str(last_month.year), str(last_month.month)))
        self.assertEqual(wizard.company_id, self.env.company)

    def test_backend_other_company_refused(self):
        other = self.env["res.company"].create({"name": "Cizí firma"})
        manager = new_test_user(
            self.env, login="elite_fiscal_manager", groups="base.group_user,point_of_sale.group_pos_manager",
            company_id=self.company.id, company_ids=self.company.ids,
        )
        wizard = self.env["elite.pos.fiscal.report.wizard"].create({"company_id": other.id, "month": "1", "year": str(fields.Date.today().year)})
        with self.assertRaises(AccessError):
            self.env["ir.actions.report"].with_user(manager)._render_qweb_html(
                "elite_pos_fiscal_report.report_fiscal", wizard.ids)

    def test_czech_labels_fallback(self):
        from odoo.addons.elite_pos_fiscal_report.models.ir_actions_report import czech_labels
        self.assertEqual(czech_labels("Company ID: 1 VAT: CZ1 Page <span class=\"page\"/> Czech Republic"),
                         "IČO: 1 DIČ: CZ1 Strana <span class=\"page\"/> Česká republika")


@tagged("post_install", "-at_install")
class TestFiscalRefunds(TestPoSCommon):
    """A refund is fiscal by the order it refunds, not by how the money goes back."""

    def setUp(self):
        super().setUp()
        self.config = self.basic_config
        self.drink = self.create_product("Drink", self.categ_basic, 121.0, tax_ids=self.taxes["tax21"].ids)
        vals = {
            "name": "Hotovost interní",
            "fiscal_report": False,
            "journal_id": self.company_data["default_journal_bank"].id,
            "receivable_account_id": self.pos_receivable_bank.id,
            "outstanding_account_id": self.outstanding_bank.id,
            "company_id": self.env.company.id,
        }
        if "eet_register" in self.env["pos.payment.method"]._fields:
            vals["eet_register"] = False
        self.internal = self.env["pos.payment.method"].create(vals)
        self.config.payment_method_ids = [(4, self.internal.id)]
        self.open_new_session()

    def order(self, qty, payments, refunded=None):
        data = self.create_ui_order_data([(self.drink, qty)], payments=payments)
        if refunded:
            data["lines"][0][2]["refunded_orderline_id"] = refunded.lines[0].id
        result = self.env["pos.order"].sync_from_ui([data])
        return self.env["pos.order"].browse(result["pos.order"][0]["id"])

    def total(self):
        day = fields.Date.context_today(self.config)
        return self.config.get_elite_fiscal_report(day.year, day.month)["total"]

    def test_refund_of_non_fiscal_order_paid_back_fiscally(self):
        sale = self.order(1, [(self.internal, 121)])
        refund = self.order(-1, [(self.cash_pm1, -121)], sale)
        self.assertEqual(refund._elite_fiscal_payments(), {})
        self.assertEqual(self.total(), 0)

    def test_refund_of_fiscal_order_paid_back_non_fiscally(self):
        sale = self.order(1, [(self.cash_pm1, 121)])
        refund = self.order(-1, [(self.internal, -121)], sale)
        self.assertEqual(refund._elite_fiscal_payments(), {self.cash_pm1: -121})
        self.assertEqual(self.total(), 0)
        ratio = self.env["pos.session"].get_elite_fiscal_ratio(self.config.current_session_id.id)
        self.assertEqual(ratio, {"fiscal": 0.0, "nonfiscal": 0.0})

    def test_refund_of_mixed_order(self):
        sale = self.order(2, [(self.cash_pm1, 60.5), (self.internal, 181.5)])
        refund = self.order(-1, [(self.internal, -121)], sale)
        self.assertAlmostEqual(refund._elite_fiscal_total(), -30.25)
        self.assertAlmostEqual(self.total(), 30.25)
