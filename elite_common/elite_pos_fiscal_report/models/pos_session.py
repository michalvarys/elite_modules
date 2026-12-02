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
