from odoo import api, fields, models


class PosPaymentMethod(models.Model):
    _inherit = "pos.payment.method"

    elite_takeaway_only = fields.Boolean(
        string="Always takeaway",
        help="Choosing this payment on a restaurant till switches the order to takeaway (its fiscal position) "
             "when the waiter has not done it, e.g. for a delivery service.")

    @api.model
    def _load_pos_data_fields(self, config_id):
        fields_list = super()._load_pos_data_fields(config_id)
        return fields_list + ["elite_takeaway_only"] if fields_list else fields_list

    def _is_write_forbidden(self, fields):
        """The switch only steers the till (it takes effect when the till reloads), so it may be set while
        a session is open, unlike the accounting fields Odoo protects."""
        return super()._is_write_forbidden(fields - {"elite_takeaway_only"})
