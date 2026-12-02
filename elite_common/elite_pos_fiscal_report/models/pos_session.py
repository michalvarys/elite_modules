from odoo import api, models


class PosSession(models.Model):
    _inherit = "pos.session"

    @api.model
    def get_elite_fiscal_ratio(self, session_id):
        """Fiscal and non-fiscal payments of the paid orders of a session, for the till's payment screen."""
        session = self.browse(session_id).exists()
        session.check_access("read")
        payments = self.env["pos.payment"].sudo().search([
            ("session_id", "=", session.id),
            ("pos_order_id.state", "in", ("paid", "done", "invoiced")),
        ])
        fiscal = sum(payments.filtered(lambda p: p.payment_method_id.fiscal_report).mapped("amount"))
        nonfiscal = sum(payments.filtered(lambda p: not p.payment_method_id.fiscal_report).mapped("amount"))
        currency = session.currency_id
        return {"fiscal": currency.round(fiscal), "nonfiscal": currency.round(nonfiscal)}

    # ------------------------------------------------------------------ closing: paired methods together

    def _elite_method_pairs(self):
        """(fiscal method, non-fiscal alternative) pairs of the session, both used by its till."""
        self.ensure_one()
        methods = self.payment_method_ids
        return [(method, method.nonfiscal_method_id) for method in methods
                if method.nonfiscal_method_id and method.nonfiscal_method_id in methods]

    def _elite_closed_payments(self, method):
        """Paid amount and number of payments of a method in the session's paid orders."""
        payments = self._get_closed_orders().payment_ids.filtered(lambda p: p.payment_method_id == method)
        return sum(payments.mapped("amount")), len(payments)

    def _elite_paired_cash(self):
        """The other cash method paired with the default cash method of the closing (Odoo counts only
        the first cash method of the till); the cash of both is in the one drawer."""
        self.ensure_one()
        default = self.payment_method_ids.filtered(lambda pm: pm.type == "cash")[:1]
        for fiscal, alternative in self._elite_method_pairs():
            if default in (fiscal, alternative):
                other = alternative if default == fiscal else fiscal
                return other if other.type == "cash" else self.env["pos.payment.method"]
        return self.env["pos.payment.method"]

    def get_closing_control_data(self):
        """The closing shows a fiscal method and its non-fiscal alternative as one row (named after the
        fiscal one); the expected cash is the cash of both."""
        data = super().get_closing_control_data()
        currency = self.currency_id
        rows = {row["id"]: row for row in data["non_cash_payment_methods"]}
        cash = data.get("default_cash_details") or {}
        merged = set()
        for fiscal, alternative in self._elite_method_pairs():
            if cash.get("id") in (fiscal.id, alternative.id):
                other = alternative if cash["id"] == fiscal.id else fiscal
                if other.type != "cash":
                    continue
                amount, _count = self._elite_closed_payments(other)
                cash["amount"] = currency.round(cash["amount"] + amount)
                cash["payment_amount"] = currency.round(cash["payment_amount"] + amount)
                cash["name"] = fiscal.name
                merged.add(other.id)
            elif fiscal.id in rows and alternative.id in rows:
                rows[fiscal.id]["amount"] = currency.round(rows[fiscal.id]["amount"] + rows[alternative.id]["amount"])
                rows[fiscal.id]["number"] += rows[alternative.id]["number"]
                merged.add(alternative.id)
        data["non_cash_payment_methods"] = [row for row in data["non_cash_payment_methods"] if row["id"] not in merged]
        return data

    def post_closing_cash_details(self, counted_cash):
        """The cashier counts the cash of the drawer, fiscal and non-fiscal together. The non-fiscal
        cash goes to its own journal as paid, so only the rest counts against the default cash method:
        a counting difference stays with it."""
        other = self._elite_paired_cash()
        if other:
            amount, _count = self._elite_closed_payments(other)
            counted_cash = self.currency_id.round(counted_cash - amount)
        return super().post_closing_cash_details(counted_cash)
