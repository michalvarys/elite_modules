from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import float_repr


class PosDiscountPreset(models.Model):
    """A discount value (%) offered as a button above the numpad of the global discount."""

    _name = "pos.discount.preset"
    _description = "POS discount preset"
    _order = "value"

    value = fields.Float("Discount (%)", required=True, digits=(5, 2))

    _sql_constraints = [
        ("value_unique", "UNIQUE(value)", "This discount preset already exists."),
    ]

    @api.constrains("value")
    def _check_value(self):
        for preset in self:
            if not 0 < preset.value <= 100:
                raise ValidationError(self.env._("A discount preset must be above 0 and at most 100 %."))

    @api.depends("value")
    def _compute_display_name(self):
        for preset in self:
            text = float_repr(preset.value, 2).rstrip("0").rstrip(".")
            preset.display_name = "%s %%" % text

    @api.model
    def name_create(self, name):
        """Typing "15" or "15 %" in the pills field creates the preset of 15 %."""
        try:
            value = float(name.replace("%", "").replace(",", ".").strip())
        except ValueError:
            raise ValidationError(self.env._("Enter the discount as a number, e.g. 15."))
        preset = self.search([("value", "=", value)], limit=1) or self.create({"value": value})
        return preset.id, preset.display_name
