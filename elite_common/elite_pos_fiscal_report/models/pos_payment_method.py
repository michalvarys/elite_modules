from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class PosPaymentMethod(models.Model):
    _inherit = "pos.payment.method"

    fiscal_report = fields.Boolean(
        "Fiskální (do reportu pro účetní)",
        compute="_compute_fiscal_report", store=True, readonly=False, precompute=True,
        help="Platby tímto způsobem jdou do měsíčního reportu pro účetní. Vypněte u interních plateb.",
    )
    nonfiscal_method_id = fields.Many2one(
        "pos.payment.method", "Nefiskální alternativa", copy=False,
        domain="[('fiscal_report', '=', False), ('id', '!=', id), ('company_id', 'in', [company_id, False])]",
        help="Způsob platby, který pokladna nabídne místo tohoto, když je na obrazovce platby vypnutý "
             "přepínač Fiskální. Musí mít vypnuté Fiskální. Do pokladen s tímto způsobem se přidá sám.",
    )

    @api.depends("type")
    def _compute_fiscal_report(self):
        for method in self:
            method.fiscal_report = method.type != "pay_later"

    @api.constrains("fiscal_report", "nonfiscal_method_id")
    def _check_nonfiscal_method(self):
        for method in self:
            alternative = method.nonfiscal_method_id
            if alternative:
                if alternative == method:
                    raise ValidationError(_("Způsob platby %s nemůže být sám sobě nefiskální alternativou.",
                                            method.name))
                if not method.fiscal_report:
                    raise ValidationError(_("Nefiskální alternativu může mít jen fiskální způsob platby (%s).",
                                            method.name))
                if alternative.fiscal_report:
                    raise ValidationError(_("Nefiskální alternativa %s musí mít vypnuté Fiskální.",
                                            alternative.name))
                if alternative.nonfiscal_method_id:
                    raise ValidationError(_("Nefiskální alternativa %s nemůže mít vlastní alternativu.",
                                            alternative.name))
            if method.fiscal_report and self.search_count([("nonfiscal_method_id", "=", method.id)], limit=1):
                raise ValidationError(_("Způsob platby %s je nefiskální alternativou, nemůže mít zapnuté Fiskální.",
                                        method.name))

    @api.model_create_multi
    def create(self, vals_list):
        methods = super().create(vals_list)
        if any(vals.get("nonfiscal_method_id") for vals in vals_list):
            self.env["pos.config"].search([("payment_method_ids", "in", methods.ids)])._elite_add_nonfiscal_methods()
        return methods

    def write(self, vals):
        result = super().write(vals)
        if vals.get("nonfiscal_method_id"):
            self.env["pos.config"].search([("payment_method_ids", "in", self.ids)])._elite_add_nonfiscal_methods()
        return result

    @api.model
    def _load_pos_data_fields(self, config_id):
        return super()._load_pos_data_fields(config_id) + ["fiscal_report", "nonfiscal_method_id"]
