{
    "name": "Elite - fiskální uzávěrka pokladny",
    "version": "18.0.1.0.0",
    "category": "Sales/Point of Sale",
    "summary": "Uzávěrka jen s fiskálními platbami v menu pokladny; uzávěrka při zavírání sčítá spárované platby.",
    "description": """
Elite - fiskální uzávěrka pokladny
==================================

Propojení modulů elite_pos_closing_receipt a elite_pos_fiscal_report. V menu pokladny přidá
„Uzávěrka“ s náhledem a tiskem uzávěrky směny jen s fiskálními platbami. Uzávěrka tištěná při
zavírání pokladny sčítá fiskální způsob platby s jeho nefiskální alternativou jako okno zavírání.
Instaluje se sám, když jsou oba moduly. Popis je v README.md.
""",
    "author": "Michal Varys",
    "website": "https://www.michalvarys.eu",
    "license": "LGPL-3",
    "depends": ["elite_pos_closing_receipt", "elite_pos_fiscal_report"],
    "assets": {
        "point_of_sale._assets_pos": [
            "elite_pos_fiscal_closing_receipt/static/src/**/*",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": True,
}
