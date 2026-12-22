from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_elite_discount_preset_ids = fields.Many2many(
        related="pos_config_id.elite_discount_preset_ids", readonly=False)
    pos_elite_discount_free_limit = fields.Float(related="pos_config_id.elite_discount_free_limit", readonly=False)
    pos_elite_discount_max = fields.Float(related="pos_config_id.elite_discount_max", readonly=False)
    pos_elite_discount_password = fields.Char(
        "Discount password", help="Unlocks discounts above the free limit. Leave empty to keep the current one.")
    pos_elite_discount_password_set = fields.Boolean(compute="_compute_pos_elite_discount_password_set")
    pos_elite_discount_password_clear = fields.Boolean(
        "Remove the password", help="Without a password, discounts are not limited.")

    @api.depends("pos_config_id.elite_discount_password_hash")
    def _compute_pos_elite_discount_password_set(self):
        for settings in self:
            settings.pos_elite_discount_password_set = bool(settings.pos_config_id.elite_discount_password_hash)

    def set_values(self):
        super().set_values()
        for settings in self:
            config = settings.pos_config_id
            if settings.pos_elite_discount_password:
                config._elite_set_discount_password(settings.pos_elite_discount_password)
            elif settings.pos_elite_discount_password_clear:
                config._elite_set_discount_password(False)
            # the plain password must not stay in the wizard record
            settings.pos_elite_discount_password = False
            settings.pos_elite_discount_password_clear = False
