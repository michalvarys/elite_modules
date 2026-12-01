from odoo import _, api, models
from odoo.exceptions import ValidationError


class PosPaymentMethod(models.Model):
    _inherit = "pos.payment.method"

    @api.depends("type", "eet_register")
    def _compute_fiscal_report(self):
        super()._compute_fiscal_report()
        for method in self:
            if method.eet_register:
                method.fiscal_report = True

    @api.constrains("eet_register", "fiscal_report")
    def _check_eet_fiscal(self):
        for method in self:
            if method.eet_register and not method.fiscal_report:
                raise ValidationError(_(
                    "Způsob platby %s se eviduje v EET, proto musí být fiskální. Aby šel použít jako "
                    "nefiskální, vypněte u něj nejdřív Evidovat v EET.", method.name))
