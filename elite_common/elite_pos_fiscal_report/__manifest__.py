{
    "name": "Elite - fiskální platby a měsíční report pro účetní",
    "version": "18.0.1.0.0",
    "category": "Sales/Point of Sale",
    "summary": "Fiskální a nefiskální způsoby platby, přepínač na obrazovce platby a tisk měsíčního reportu "
               "fiskálních plateb s rozpisem DPH z pokladny.",
    "description": """
Elite - fiskální platby a měsíční report pro účetní
===================================================

U způsobu platby se zaškrtává, jestli je fiskální (jde do reportu pro účetní), a jde mu přiřadit
nefiskální alternativu. Na obrazovce platby je pak přepínač Fiskální: vypnutý nabízí nefiskální
alternativy pro interní platby. Z menu pokladny jde vytisknout měsíční report fiskálních plateb
s rozpisem DPH podle sazeb, z backendu
(Pokladna → Reporty) jako PDF. Popis je v README.md.
""",
    "author": "Michal Varys",
    "website": "https://www.michalvarys.eu",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": [
        "security/ir.model.access.csv",
        "data/res_country_data.xml",
        "views/pos_payment_method_views.xml",
        "report/fiscal_report_templates.xml",
        "wizard/fiscal_report_wizard_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "elite_pos_fiscal_report/static/src/**/*",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
}
