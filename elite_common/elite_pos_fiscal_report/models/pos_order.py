from collections import defaultdict

from odoo import models


class PosOrder(models.Model):
    _inherit = "pos.order"

    def _elite_fiscal_payments(self):
        """Fiscal part of this paid order as {fiscal payment method: amount}.

        A sale counts with its payments by fiscal methods. A refund counts with the fiscal share of
        the orders it refunds, whatever method pays the money back: refunding a non-fiscal order is
        never fiscal and refunding a fiscal order always is. The amount goes to the fiscal methods
        of the refunded order in their proportion. Lines of a refund that refund nothing count as a
        sale paid by the refund's fiscal methods. Every fiscal output (monthly report, fiscal
        closing, till ratio) uses this, so they always agree."""
        self.ensure_one()
        currency = self.currency_id
        result = defaultdict(float)
        refund_lines = self.lines.filtered("refunded_orderline_id")
        own = defaultdict(float)
        for payment in self.payment_ids:
            if payment.payment_method_id.fiscal_report:
                own[payment.payment_method_id] += payment.amount
        if not refund_lines:
            return {method: amount for method, amount in own.items() if not currency.is_zero(amount)}
        for original in refund_lines.refunded_orderline_id.order_id:
            if currency.is_zero(original.amount_total):
                continue
            original_fiscal = original._elite_fiscal_payments()
            lines = refund_lines.filtered(lambda line: line.refunded_orderline_id.order_id == original)
            share = sum(lines.mapped("price_subtotal_incl")) / original.amount_total
            for method, amount in original_fiscal.items():
                result[method] += amount * share
        other = sum((self.lines - refund_lines).mapped("price_subtotal_incl"))
        own_total = sum(own.values())
        if not currency.is_zero(other) and not currency.is_zero(own_total):
            for method, amount in own.items():
                result[method] += other * amount / own_total
        return {method: amount for method, amount in result.items() if not currency.is_zero(amount)}

    def _elite_fiscal_total(self):
        return sum(self._elite_fiscal_payments().values())
