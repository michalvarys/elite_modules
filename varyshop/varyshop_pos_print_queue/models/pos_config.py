from odoo import fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    varyshop_print_queue = fields.Boolean(
        string="Print queue",
        default=False,
        copy=False,
        help="On: kitchen tickets for print queue printers go through the server and the Varyshop POS "
        "app on the till prints them, whichever device sent the order. Off: the till with the app "
        "prints them directly, like other preparation printers; other devices do not print.",
    )
