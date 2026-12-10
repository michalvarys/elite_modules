from odoo import api, fields, models


class PosPrinter(models.Model):
    _inherit = "pos.printer"

    printer_type = fields.Selection(
        selection_add=[("varyshop_queue", "Varyshop POS app (print queue)")],
        ondelete={"varyshop_queue": "set default"},
    )
    queue_address = fields.Char(
        string="Printer address at the till",
        help="Where the Varyshop POS app on the till sends the ticket: COM3, 192.168.1.50:9100 or "
        "the name of a printer installed in Windows, optionally prefixed with star: or escpos:. "
        "Empty: the kitchen printer set in the app.",
    )
    print_job_ids = fields.One2many("pos.print.job", "printer_id", string="Print jobs")

    @api.model
    def _load_pos_data_fields(self, config_id):
        # The Varyshop POS app prints directly to this address when the print queue is off.
        return super()._load_pos_data_fields(config_id) + ["queue_address"]
