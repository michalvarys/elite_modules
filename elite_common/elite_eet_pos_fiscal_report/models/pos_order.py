from odoo import models


class PosOrder(models.Model):
    _inherit = "pos.order"

    def _elite_fiscal_payments(self):
        """With EET running on the till, the fiscal part of an order is exactly its sale in EET.

        An order with an EET sale counts with the sale's amount, spread over its fiscal methods.
        An order paid while EET was running that has no EET sale is not fiscal at all, so the
        accountant's report and the fiscal closing never show anything EET did not get. Orders
        from before EET started, or from tills without EET, keep the plain rule."""
        self.ensure_one()
        methods = super()._elite_fiscal_payments()
        order = self.sudo()
        sale = order.eet_sale_ids[:1]
        device = order.config_id.eet_device_id
        if not sale:
            running = device and device.active_eet and not (
                device.start_datetime and order.date_order < device.start_datetime)
            return {} if running else methods
        currency = order.currency_id
        amount = sale.celk_trzba
        if currency.is_zero(amount):
            return {}
        total = sum(methods.values())
        if not methods or currency.is_zero(total):
            fallback = order.payment_ids.payment_method_id.filtered("fiscal_report")[:1] or (
                order.config_id.payment_method_ids.filtered("fiscal_report")[:1])
            return {fallback: amount} if fallback else {}
        return {method: value * amount / total for method, value in methods.items()}
