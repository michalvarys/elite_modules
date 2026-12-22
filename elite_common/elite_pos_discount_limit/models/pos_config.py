import hashlib
import secrets

from odoo import api, fields, models
from odoo.exceptions import ValidationError


DEFAULT_PRESETS = (10, 15, 20, 25, 30, 40, 50, 70)


def _default_presets(self):
    """The presets of the module's data; presets added later for one till do not spread to new tills."""
    Preset = self.env["pos.discount.preset"]
    return Preset.browse([preset.id for value in DEFAULT_PRESETS
                          if (preset := self.env.ref("elite_pos_discount_limit.discount_preset_%d" % value,
                                                     raise_if_not_found=False))])


class PosConfig(models.Model):
    _inherit = "pos.config"

    elite_discount_preset_ids = fields.Many2many(
        "pos.discount.preset", string="Discount presets", default=_default_presets,
        help="Buttons above the numpad of the global discount.")
    elite_discount_preset_values = fields.Json(compute="_compute_elite_discount_preset_values")
    elite_discount_free_limit = fields.Float(
        "Free discount limit (%)", default=10.0, digits=(5, 2),
        help="Discounts up to this value need no password.")
    elite_discount_max = fields.Float(
        "Maximum discount (%)", default=70.0, digits=(5, 2),
        help="Discounts above this value are refused, even with the password.")
    # only a salted hash reaches the database and the till; the till checks a typed password against it
    elite_discount_password_salt = fields.Char(copy=False)
    elite_discount_password_hash = fields.Char(copy=False)

    @api.depends("elite_discount_preset_ids.value")
    def _compute_elite_discount_preset_values(self):
        for config in self:
            config.elite_discount_preset_values = sorted(config.elite_discount_preset_ids.mapped("value"))

    @api.constrains("elite_discount_free_limit", "elite_discount_max")
    def _check_elite_discount_limits(self):
        for config in self:
            if not 0 <= config.elite_discount_free_limit <= config.elite_discount_max <= 100:
                raise ValidationError(self.env._(
                    "The free discount limit must be between 0 and the maximum discount, "
                    "and the maximum at most 100 %."))

    def _elite_set_discount_password(self, password):
        """Stores a salted SHA-256 hash of `password`; an empty password turns the limits off."""
        for config in self:
            if not password:
                config.write({"elite_discount_password_salt": False, "elite_discount_password_hash": False})
                continue
            salt = secrets.token_hex(16)
            config.write({
                "elite_discount_password_salt": salt,
                "elite_discount_password_hash": hashlib.sha256((salt + password).encode()).hexdigest(),
            })

    @api.model
    def _load_pos_data_fields(self, config_id):
        fields_list = super()._load_pos_data_fields(config_id)
        if fields_list:  # an empty list means every field
            fields_list += ["elite_discount_preset_values", "elite_discount_free_limit", "elite_discount_max",
                            "elite_discount_password_salt", "elite_discount_password_hash"]
        return fields_list
