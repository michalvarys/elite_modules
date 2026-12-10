from odoo import api, fields, models


class PosConfig(models.Model):
    _inherit = "pos.config"

    product_favorites_first = fields.Boolean(
        "Oblíbené produkty první",
        help="Produkty označené hvězdičkou (oblíbené) se v pokladně ukážou před ostatními.",
    )
    product_order = fields.Selection(
        [("name", "Podle názvu"), ("sales", "Podle prodejnosti"), ("sequence", "Podle pořadí produktů")],
        string="Řazení produktů", default="name", required=True,
        help="Podle prodejnosti: nejdřív produkty, kterých se v této pokladně za zvolené období "
             "prodalo nejvíc kusů; neprodávané na konci podle názvu. Podle pořadí produktů: jak jsou "
             "seřazené v seznamu produktů (přetažením), při shodě podle názvu.",
    )
    product_sales_days = fields.Integer(
        "Prodejnost za posledních (dní)", default=90,
        help="Období, ze kterého se počítá prodejnost produktů. Načte se při otevření pokladny.",
    )

    _sql_constraints = [
        ("product_sales_days_positive", "CHECK(product_sales_days > 0)",
         "Období prodejnosti musí být alespoň 1 den."),
    ]

    def _get_product_sales(self):
        """{product_id: quantity sold} by this till in the last `product_sales_days` days."""
        self.ensure_one()
        if self.product_order != "sales":
            return {}
        since = fields.Datetime.subtract(fields.Datetime.now(), days=self.product_sales_days or 90)
        groups = self.env["pos.order.line"].sudo()._read_group(
            [("order_id.config_id", "=", self.id),
             ("order_id.state", "in", ("paid", "done", "invoiced")),
             ("order_id.date_order", ">=", since)],
            ["product_id"], ["qty:sum"],
        )
        return {product.id: qty for product, qty in groups if product and qty > 0}


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    pos_product_favorites_first = fields.Boolean(related="pos_config_id.product_favorites_first", readonly=False)
    pos_product_order = fields.Selection(related="pos_config_id.product_order", readonly=False)
    pos_product_sales_days = fields.Integer(related="pos_config_id.product_sales_days", readonly=False)
