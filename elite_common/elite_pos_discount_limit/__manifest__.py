{
    "name": "Elite - POS discount limit",
    "version": "18.0.1.0.0",
    "category": "Sales/Point of Sale",
    "summary": "Discount presets above the numpad; discounts above a free limit need a password.",
    "description": """
Discount presets shown above the numpad of the global discount. Per till: a free limit up to which
the cashier gives a discount alone, a maximum, and a password that unlocks discounts between the two,
for the global discount and for the line discount (%). An empty password keeps today's behaviour.
See README.md.
""",
    "author": "Michal Varys",
    "website": "https://www.michalvarys.eu",
    "license": "LGPL-3",
    "depends": ["pos_discount"],
    "data": [
        "security/ir.model.access.csv",
        "data/discount_preset_data.xml",
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "elite_pos_discount_limit/static/src/**/*",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
