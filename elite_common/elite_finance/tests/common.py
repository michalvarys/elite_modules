from odoo import fields
from odoo.tests import TransactionCase


class FinanceCase(TransactionCase):
    """A unit with its own company, till and user group. Receipts are written straight to the
    database in the sold state: the reports only read them, a till session is not needed."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env["res.company"].create({"name": "Test provoz"})
        cls.env.user.company_ids |= cls.company
        cls.env = cls.env(context=dict(cls.env.context, tz="Europe/Prague",
                                       allowed_company_ids=[cls.company.id]))
        cls.env.user.tz = "Europe/Prague"
        cls.cash = cls.env["pos.payment.method"].create({"name": "Test hotově", "company_id": cls.company.id})
        cls.config = cls.create_till(cls.company)
        cls.group = cls.env["res.groups"].create({
            "name": "Test výdaje", "implied_ids": [(4, cls.env.ref("elite_finance.group_expense").id)]})
        cls.unit = cls.env["elite.finance.unit"].create({
            "name": "Test provoz", "company_id": cls.company.id, "reader_group_id": cls.group.id})
        cls.env["ir.model.data"].create({"module": "elite_finance", "name": "unit_for_tests",
                                         "model": "elite.finance.unit", "res_id": cls.unit.id})
        cls.drinks = cls.env["pos.category"].create({"name": "Test nápoje"})
        cls.cola = cls.create_product("Test cola", cls.drinks)
        cls.hour = cls.create_product("Test hodina")
        cls.rent = cls.env.ref("elite_finance.expense_category_rent")
        cls.goods = cls.env.ref("elite_finance.expense_category_goods")

    @classmethod
    def create_till(cls, company):
        journal = cls.env["account.journal"].search([("company_id", "=", company.id), ("type", "=", "sale")], limit=1) \
            or cls.env["account.journal"].create({"name": "Test", "code": "TFIN", "type": "sale", "company_id": company.id})
        return cls.env["pos.config"].create({
            "name": "Test pokladna", "company_id": company.id, "journal_id": journal.id,
            "invoice_journal_id": journal.id, "payment_method_ids": [(6, 0, cls.cash.ids)]})

    @classmethod
    def create_product(cls, name, category=None):
        return cls.env["product.product"].create({
            "name": name, "available_in_pos": True, "pos_categ_ids": [(6, 0, category.ids if category else [])]})

    @classmethod
    def sell(cls, when, *lines, state="done"):
        """lines = (product, quantity, amount including VAT); when = UTC"""
        session = cls.env["pos.session"].search([("config_id", "=", cls.config.id)], limit=1) \
            or cls.env["pos.session"].create({"config_id": cls.config.id, "user_id": cls.env.uid})
        total = sum(amount for _p, _q, amount in lines)
        order = cls.env["pos.order"].create({
            "session_id": session.id, "company_id": cls.company.id, "date_order": when,
            "amount_total": total, "amount_tax": 0, "amount_paid": total, "amount_return": 0,
            "lines": [(0, 0, {"name": "x", "product_id": p.id, "qty": q, "price_unit": amount / q,
                              "price_subtotal": amount / 1.21, "price_subtotal_incl": amount}) for p, q, amount in lines],
            "payment_ids": [(0, 0, {"amount": total, "payment_method_id": cls.cash.id,
                                    "payment_date": fields.Datetime.to_datetime(when)})]})
        order.flush_recordset()
        cls.env.cr.execute("update pos_order set state = %s where id = %s", (state, order.id))
        order.invalidate_recordset()
        return order

    @classmethod
    def expense(cls, **vals):
        return cls.env["elite.finance.expense"].create(dict({
            "unit_id": cls.unit.id, "name": "Test výdaj", "date": "2031-05-12", "category_id": cls.rent.id,
            "amount": 300, "vat_rate": "0"}, **vals))

    def dashboard(self, *args, **kw):
        return self.env["elite.finance.dashboard"].get_data("elite_finance.unit_for_tests", *args, **kw)
