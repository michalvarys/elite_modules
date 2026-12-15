{
    "name": "Elite - výdaje a přehled příjmů",
    "version": "18.0.1.0.0",
    "category": "Accounting",
    "summary": "Ruční zápis výdajů pobočky a přehled, který je porovná s prodejem v pokladně (PoS).",
    "description": """
Elite - výdaje a přehled příjmů
===============================

Společný základ pro pobočky (herna Elite Arena, Elite Trafika): výdaje s kategoriemi, doklady
a měsíčním opakováním, součty prodeje z pokladny a přehled příjmů, výdajů a rozdílu.
Sám nemá v menu aplikaci, tu přidává modul pobočky. Popis je v README.md.
""",
    "author": "Michal Varys",
    "website": "https://www.michalvarys.eu",
    "license": "LGPL-3",
    "depends": ["mail", "point_of_sale"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/expense_category_data.xml",
        "views/expense_views.xml",
        "views/unit_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "elite_finance/static/src/dashboard/*",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
