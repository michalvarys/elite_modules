{
    "name": "Elite - řazení produktů v pokladně",
    "version": "18.0.1.1.0",
    "category": "Sales/Point of Sale",
    "summary": "Oblíbené produkty první a řazení produktů v pokladně podle prodejnosti nebo pořadí.",
    "description": """
Elite - řazení produktů v pokladně
==================================

V nastavení pokladny přibude „Oblíbené produkty první“ (produkty s hvězdičkou se v pokladně ukážou
před ostatními) a „Řazení produktů“: podle názvu (jako v Odoo), podle prodejnosti, tj. prodaného
množství v této pokladně za posledních N dní, nebo podle pořadí produktů. Popis je v README.md.
""",
    "author": "Michal Varys",
    "website": "https://www.michalvarys.eu",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": [
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "elite_pos_product_order/static/src/product_order.js",
        ],
    },
    "installable": True,
    "application": False,
}
