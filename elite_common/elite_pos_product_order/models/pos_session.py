from odoo import models


class PosSession(models.Model):
    _inherit = "pos.session"

    def _load_pos_data(self, data):
        result = super()._load_pos_data(data)
        # JSON object keys are strings; the POS reads them by product id
        result["data"][0]["_elite_product_sales"] = {
            str(product_id): qty for product_id, qty in self.config_id._get_product_sales().items()}
        return result
