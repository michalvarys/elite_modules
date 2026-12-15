from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestTrafikaFinance(TransactionCase):

    def test_overview_and_expense(self):
        unit = self.env.ref("elite_trafika_finance.unit_trafika")
        xmlid = "elite_trafika_finance.unit_trafika"
        before = self.env["elite.finance.dashboard"].get_data(xmlid, "2031-05-01", "2031-05-31")["kpi"]["expenses"]
        self.env["elite.finance.expense"].create({
            "unit_id": unit.id, "name": "Nájem", "date": "2031-05-05", "amount": 1000,
            "category_id": self.env.ref("elite_finance.expense_category_rent").id})
        data = self.env["elite.finance.dashboard"].get_data(xmlid, "2031-05-01", "2031-05-31")
        self.assertEqual(data["kpi"]["expenses"], before + 1000)
        company = self.env["res.company"].search([("name", "=", "Elite Trafika")], limit=1)
        if company:
            self.assertEqual(unit.company_id, company)
