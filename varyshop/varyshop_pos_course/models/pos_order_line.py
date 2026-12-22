from odoo import api, fields, models


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    course = fields.Integer(string="Course", default=1, help="Course of the meal the item belongs to (1, 2, 3…).")

    @api.model
    def _load_pos_data_fields(self, config_id):
        fields_list = super()._load_pos_data_fields(config_id)
        # An empty list means "all fields"; only extend an explicit list.
        if fields_list and "course" not in fields_list:
            fields_list = fields_list + ["course"]
        return fields_list
