{
    "name": "Varyshop – tisková fronta pokladny",
    "summary": "Bony do kuchyně a baru z jakéhokoli zařízení: tisknou se přes aplikaci Varyshop POS na pokladně s tiskárnou",
    "description": """
Preparation printers of type "Varyshop POS (print queue)" are not printed by the device that sends
the order (phone, tablet, another till). The ticket is stored on the server as a print job, and the
Varyshop POS app on the till with the printer claims, prints and confirms it.
""",
    "version": "18.0.1.1.0",
    "category": "Sales/Point of Sale",
    "author": "Varyshop",
    "website": "https://www.varyshop.eu",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": [
        "security/ir.model.access.csv",
        "security/security.xml",
        "views/pos_print_job_views.xml",
        "views/pos_printer_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "varyshop_pos_print_queue/static/src/app/**/*",
        ],
    },
    "installable": True,
}
