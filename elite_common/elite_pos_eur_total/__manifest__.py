{
    "name": "Elite - celkem v EUR na účtence",
    "version": "18.0.1.0.1",
    "category": "Sales/Point of Sale",
    "summary": "Částka v eurech podle zvoleného kurzu na platební obrazovce a na účtence.",
    "description": """
Elite - celkem v EUR na účtence
===============================

V nastavení pokladny přibude „Kurz EUR na účtence“ (výchozí 22 Kč/€). Pokladna pak pod celkovou
částkou ukáže menším písmem částku v eurech, na platební obrazovce i na účtence, aby pokladní
věděl(a), kolik eur si vzít, a host viděl přepočet. Platby, EET ani uzávěrka se nemění.
Prázdný kurz (0) řádek v eurech vypne. Popis je v README.md.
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
            "elite_pos_eur_total/static/src/eur_total.js",
            "elite_pos_eur_total/static/src/eur_total.xml",
        ],
    },
    "installable": True,
    "application": False,
}
