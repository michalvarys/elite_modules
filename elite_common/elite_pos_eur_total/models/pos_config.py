from odoo import fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    eur_rate = fields.Float(
        "Kurz EUR na účtence", default=22.0, digits=(12, 2),
        help="Kolik korun je 1 €. Pokladna podle něj ukáže celkovou částku v eurech na platební "
             "obrazovce a na účtence. 0 = částku v eurech neukazovat.",
    )

    _sql_constraints = [
        ("eur_rate_not_negative", "CHECK(eur_rate >= 0)", "Kurz EUR nesmí být záporný."),
    ]


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_eur_rate = fields.Float(related="pos_config_id.eur_rate", readonly=False)
