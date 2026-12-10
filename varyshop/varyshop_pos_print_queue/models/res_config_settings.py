from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_varyshop_print_queue = fields.Boolean(related="pos_config_id.varyshop_print_queue", readonly=False)
