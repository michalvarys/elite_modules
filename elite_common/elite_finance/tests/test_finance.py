from datetime import date

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from ..models.expense import add_months
from .common import FinanceCase


@tagged("post_install", "-at_install")
class TestFinance(FinanceCase):

    def user(self, login, groups):
        return self.env["res.users"].with_context(no_reset_password=True).create({
            "name": login, "login": login, "company_id": self.company.id, "company_ids": [(6, 0, self.company.ids)],
            "groups_id": [(6, 0, (self.env.ref("base.group_user") | groups).ids)]})

    # --------------------------------------------------------------- expenses
    def test_add_months_keeps_end_of_month(self):
        self.assertEqual(add_months(date(2031, 1, 31), 1), date(2031, 2, 28))
        self.assertEqual(add_months(date(2031, 11, 15), 3), date(2032, 2, 15))

    def test_amount_and_vat(self):
        with self.assertRaises(ValidationError):
            self.expense(amount=0)
        e = self.expense(amount=1210, vat_rate="21")
        self.assertEqual((e.amount_untaxed, e.amount_vat), (1000, 210))

    def test_monthly_copies(self):
        first = self.expense(name="Nájem", date="2031-01-31", amount=20000, repeat_monthly_until="2031-04-30")
        copies = self.env["elite.finance.expense"].search([("recurring_origin_id", "=", first.id)], order="date")
        self.assertEqual([str(c.date) for c in copies], ["2031-02-28", "2031-03-31", "2031-04-30"])
        self.assertEqual(copies.unit_id, self.unit)
        with self.assertRaises(ValidationError):
            self.expense(repeat_monthly_until="2031-05-01")

    def test_attachment_filter(self):
        with_doc, without = self.expense(name="S dokladem"), self.expense(name="Bez dokladu")
        self.env["ir.attachment"].create({"name": "uctenka.pdf", "res_model": "elite.finance.expense",
                                          "res_id": with_doc.id, "raw": b"%PDF-1.4"})
        missing = self.env["elite.finance.expense"].search(
            [("has_attachment", "=", False), ("id", "in", (with_doc | without).ids)])
        self.assertEqual(missing, without)

    def test_other_unit_is_invisible(self):
        mine = self.expense()
        other_group = self.env["res.groups"].create({
            "name": "Jiný provoz", "implied_ids": [(4, self.env.ref("elite_finance.group_expense").id)]})
        reader, stranger = self.user("fin_reader", self.group), self.user("fin_stranger", other_group)
        Expense = self.env["elite.finance.expense"]
        self.assertEqual(Expense.with_user(reader).search([("id", "=", mine.id)]), mine)
        self.assertEqual(Expense.with_user(reader)._default_unit(), self.unit)
        self.assertFalse(Expense.with_user(stranger).search([("id", "=", mine.id)]))
        with self.assertRaises(AccessError):
            Expense.with_user(stranger).create({"unit_id": self.unit.id, "name": "x", "amount": 1,
                                                "category_id": self.rent.id})
        with self.assertRaises(AccessError):
            self.env["elite.finance.dashboard"].with_user(stranger).get_data("elite_finance.unit_for_tests")
        # the reader has no rights of the till and still gets the sums
        self.sell("2031-05-10 10:00:00", (self.cola, 1, 50))
        data = self.env["elite.finance.dashboard"].with_user(reader).get_data(
            "elite_finance.unit_for_tests", "2031-05-10", "2031-05-10")
        self.assertEqual(data["kpi"]["sales"], 50)
        self.assertFalse(data["finance"]["can_open_sales"])

    # --------------------------------------------------------------- overview
    def test_sales_expenses_and_result(self):
        self.sell("2031-05-10 10:00:00", (self.cola, 2, 110), (self.hour, 1, 75))
        self.sell("2031-05-10 22:30:00", (self.cola, 1, 55))        # 11 May 00:30 in Prague
        self.sell("2031-05-11 10:00:00", (self.cola, -1, -55))      # refund
        self.sell("2031-05-11 11:00:00", (self.cola, 1, 999), state="cancel")
        self.sell("2031-05-03 10:00:00", (self.cola, 1, 55))        # comparison period
        self.expense(date="2031-05-10", amount=121, vat_rate="21", category_id=self.goods.id, name="Nápoje")
        self.expense(date="2031-05-11", amount=300)
        data = self.dashboard("2031-05-10", "2031-05-16", "2031-05-03", "2031-05-09")
        k = data["kpi"]
        self.assertEqual((k["sales"], k["sales_orders"], k["expenses"], k["expenses_untaxed"], k["result"]),
                         (185, 2, 421, 400, -236))
        self.assertEqual(data["kpi_previous"]["sales"], 55)
        self.assertEqual([r["sales"] for r in data["daily"][:3]], [185, 0, 0])
        self.assertEqual(data["daily"][0]["by_category"], {str(self.goods.id): 121})
        f = data["finance"]
        self.assertEqual([(r["name"], r["quantity"], r["amount"]) for r in f["sales_products"]],
                         [("Test cola", 2, 110), ("Test hodina", 1, 75)])
        self.assertEqual({r["label"]: r["amount"] for r in f["sales_categories"]}, {"Test nápoje": 110, "Bez skupiny": 75})
        self.assertEqual(f["sales_payments"], [{"label": "Test hotově", "amount": 185}])
        self.assertEqual([r["name"] for r in f["top_expenses"]], ["Test výdaj", "Nápoje"])
        self.assertEqual(f["first_sale"], "2031-05-03")

    def test_only_tills_of_the_unit(self):
        self.sell("2031-05-10 10:00:00", (self.cola, 1, 55))
        second = self.create_till(self.company)
        self.assertEqual(set(self.unit._till_ids()), {self.config.id, second.id})
        self.unit.pos_config_ids = second
        self.assertEqual(self.dashboard("2031-05-10", "2031-05-10")["kpi"]["sales"], 0)
        self.unit.write({"pos_config_ids": [(5,)], "company_id": False})
        self.assertEqual(self.unit._till_ids(), [])
        self.assertFalse(self.dashboard()["finance"]["first_sale"])

    def test_from_the_start_ignores_planned_rent(self):
        self.expense(date="2026-01-01", repeat_monthly_until="2028-06-01")
        bounds = self.env["elite.finance.report"]._bounds(self.unit, True)
        self.assertEqual(bounds["first"], date(2026, 1, 1))
        self.assertLessEqual(bounds["last"], date.today())

    def test_link_company_keeps_the_users_choice(self):
        Unit, xmlid = self.env["elite.finance.unit"], "elite_finance.unit_for_tests"
        Unit._link_company(xmlid, "Nějaká jiná")
        self.assertEqual(self.unit.company_id, self.company)
        self.unit.company_id = False
        Unit._link_company(xmlid, "Test provoz")
        self.assertEqual(self.unit.company_id, self.company)

    def test_views_load(self):
        for view in ("list", "form", "pivot", "graph", "search"):
            self.env["elite.finance.expense"].get_view(view_type=view)
