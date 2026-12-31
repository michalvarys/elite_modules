import logging
from datetime import timedelta

from odoo import _, api, fields, models

from odoo.addons.elite_eet.eet import fields as eet_fields

_logger = logging.getLogger(__name__)

# An order reaching the server later than this after payment was not sent at
# payment (till offline), so EET gets it as a repeated sending.
LATE_SYNC = timedelta(minutes=5)


class PosOrder(models.Model):
    _inherit = "pos.order"

    eet_sale_ids = fields.One2many("elite.eet.sale", "pos_order_id", "Tržby EET")
    eet_sale_id = fields.Many2one("elite.eet.sale", "Tržba EET", compute="_compute_eet_sale")
    eet_state = fields.Selection(
        [("pending", "Čeká"), ("registered", "Evidováno"), ("error", "Chyba")],
        "Stav EET", compute="_compute_eet_sale",
    )
    eet_pok = fields.Char("POK", compute="_compute_eet_sale")

    @api.depends("eet_sale_ids.state", "eet_sale_ids.pok")
    def _compute_eet_sale(self):
        for order in self:
            sale = order.eet_sale_ids[:1]
            order.eet_sale_id = sale
            order.eet_state = sale.state
            order.eet_pok = sale.pok

    @api.model
    def sync_from_ui(self, orders):
        return super(PosOrder, self.with_context(elite_eet_from_ui=True)).sync_from_ui(orders)

    def _process_saved_order(self, draft):
        order_id = super()._process_saved_order(draft)
        if not draft and self.env.context.get("elite_eet_from_ui") and self.state in ("paid", "done", "invoiced"):
            # An EET problem must never stop the till from saving a paid order.
            try:
                with self.env.cr.savepoint():
                    self._eet_create_sale()
            except Exception:  # noqa: BLE001
                _logger.exception("EET: no sale created for POS order %s", self.id)
                device = self.sudo().config_id.eet_device_id
                if device:
                    device._eet_notify(
                        _("Tržba EET nevznikla"),
                        _("U objednávky %s se nepodařilo vytvořit tržbu EET. Zkontrolujte ji a evidujte ručně.",
                          self.name),
                    )
        return order_id

    def _eet_porad_cis(self):
        """Receipt number for EET: unique by construction (order id), max 25 characters.

        Odoo names every refund of an order the same ("<order> REFUND"), and long till
        names would lose the sequence number when truncated, so the id is appended.
        """
        self.ensure_one()
        suffix = "#%s" % self.id
        base = eet_fields.sanitize_text(self.name or "", 25 - len(suffix)) if self.name else ""
        return "%s%s" % (base, suffix)

    def _eet_create_sale(self):
        """Create the EET sale of a paid till order and send it after commit."""
        self.ensure_one()
        order = self.sudo()
        device = order.config_id.eet_device_id
        if (
            not device
            or not device.active_eet
            or (device.start_datetime and order.date_order < device.start_datetime)
            or order.eet_sale_ids
        ):
            return self.env["elite.eet.sale"]
        amounts = order._eet_refund_amounts() if order.lines.refunded_orderline_id else order._eet_sale_amounts()
        if not amounts:
            return self.env["elite.eet.sale"]
        sale = self.env["elite.eet.sale"].sudo().create({
            "device_id": device.id,
            "pos_order_id": order.id,
            "source_ref": order.name,
            "porad_cis": order._eet_porad_cis(),
            "dat_trzby": order.date_order,
            **amounts,
        })
        first_send = fields.Datetime.now() - order.date_order <= LATE_SYNC
        sale._eet_send_after_commit(first_send=first_send)
        return sale

    def _eet_sale_amounts(self):
        """EET amounts of a sale: the payments by methods registered in EET."""
        self.ensure_one()
        payments = self.payment_ids.filtered(lambda p: p.payment_method_id.eet_register)
        if not payments:
            return {}
        return {
            "celk_trzba": sum(payments.mapped("amount")),
            "cerp_zuct": sum(payments.filtered(lambda p: p.payment_method_id.eet_voucher_redemption).mapped("amount")),
            "urceno_cerp_zuct": sum(
                self.lines.filtered(lambda line: line.product_id.eet_prepaid_voucher).mapped("price_subtotal_incl")
            ),
        }

    def _eet_refund_amounts(self):
        """EET amounts of a refund, taken from the refunded orders, not from how the money goes back.

        A refund goes to EET only for the part that the refunded order registered in EET: refunding
        an order paid by a non-registered method never reaches EET, whatever method pays the money
        back, and refunding a registered order always does. A refunded order paid partly by a
        non-registered method gives back its registered share. Lines added to the refund that refund
        nothing count as a sale when the order has a payment registered in EET."""
        self.ensure_one()
        currency = self.currency_id
        celk = cerp = urceno = 0.0
        refund_lines = self.lines.filtered("refunded_orderline_id")
        for original in refund_lines.refunded_orderline_id.order_id:
            sale = original.eet_sale_ids[:1]
            if not sale or currency.is_zero(original.amount_total):
                continue
            lines = refund_lines.filtered(lambda line: line.refunded_orderline_id.order_id == original)
            share = sum(lines.mapped("price_subtotal_incl")) / original.amount_total
            celk += sale.celk_trzba * share
            cerp += sale.cerp_zuct * share
            vouchers = original.lines.filtered(lambda line: line.product_id.eet_prepaid_voucher)
            voucher_total = sum(vouchers.mapped("price_subtotal_incl"))
            if not currency.is_zero(voucher_total):
                refunded = sum(lines.filtered(lambda line: line.product_id.eet_prepaid_voucher)
                               .mapped("price_subtotal_incl"))
                urceno += sale.urceno_cerp_zuct * refunded / voucher_total
        other_lines = self.lines - refund_lines
        if other_lines and self.payment_ids.filtered(lambda p: p.payment_method_id.eet_register):
            celk += sum(other_lines.mapped("price_subtotal_incl"))
            urceno += sum(other_lines.filtered(lambda line: line.product_id.eet_prepaid_voucher)
                          .mapped("price_subtotal_incl"))
        if currency.is_zero(celk):
            return {}
        return {
            "celk_trzba": currency.round(celk),
            "cerp_zuct": currency.round(cerp),
            "urceno_cerp_zuct": currency.round(urceno),
        }
