from odoo import api, models


class ResCountry(models.Model):
    _inherit = "res.country"

    @api.model
    def _elite_set_cz_vat_label(self):
        """Czech documents label the VAT number DIČ; Odoo has "VAT" for the Czech Republic."""
        czech = self.env.ref("base.cz", raise_if_not_found=False)
        if czech:
            czech.vat_label = "DIČ"
            langs = [code for code, _name in self.env["res.lang"].get_installed() if code != "en_US"]
            if langs:
                czech.update_field_translations("vat_label", {lang: "DIČ" for lang in langs})
