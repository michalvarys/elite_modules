{
    "name": "Rozcestník IMI & Jack",
    "version": "18.0.1.1.0",
    "category": "Website",
    "summary": "Stránka /imi-jack: bannery nahoře, karty IMI a Jack Grill Bar a mezi nimi logo partnera (Coca-Cola).",
    "description": """
Rozcestník IMI & Jack
=====================

Jedna stránka na /imi-jack, kterou si host otevře z QR kódu u stolu: nahoře se střídají bannery,
pod nimi vede karta IMI na imi-restaurant.cz a karta Jack na jackgrillbar.cz a mezi kartami je
medailon partnera s logem a odkazem. V horní liště jsou jídelní lístky obou restaurací
a přepínač jazyků webu (cs, en, de, ru). Bannery, karty i partnera mění správce webu v Odoo,
bez zásahu do kódu. Popis je v README.md.
""",
    "author": "Michal Varys",
    "website": "https://www.michalvarys.eu",
    "license": "LGPL-3",
    "depends": ["website"],
    "data": [
        "security/ir.model.access.csv",
        "data/landing_data.xml",
        "views/landing_views.xml",
        "views/landing_templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "elite_imi_jack_landing/static/src/landing.scss",
            "elite_imi_jack_landing/static/src/landing.js",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
    "auto_install": False,
}
