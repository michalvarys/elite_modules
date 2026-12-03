{
    "name": "Rozcestníky Elite",
    "version": "18.0.1.0.0",
    "category": "Website",
    "summary": "Domovské stránky webů jako rozcestník: bannery nahoře, pod nimi karty firem nebo restaurací (IMI & Jack, Elite).",
    "description": """
Rozcestníky Elite
=================

Rozcestník je domovská stránka (/) vlastního webu: nahoře se střídají bannery, pod nimi karty, které vedou
na weby firem nebo restaurací, volitelně medailon partnera mezi dvěma kartami. Modul zakládá dva weby:
IMI & Jack (imi-jack.elite-company.cz, karty IMI a Jack, partner Coca-Cola) a Elite (www.elite-company.cz,
karty IMI & Jack, Elite Arena, Elite Trafika a Elite Vet). Jazyky cs, en, de, ru. Bannery, karty i partnera mění
správce webu v Odoo, bez zásahu do kódu. Popis je v README.md.
""",
    "author": "Michal Varys",
    "website": "https://www.michalvarys.eu",
    "license": "LGPL-3",
    "depends": ["website"],
    "data": [
        "security/ir.model.access.csv",
        "data/website_data.xml",
        "data/landing_data.xml",
        "views/landing_views.xml",
        "views/landing_templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "elite_landing/static/src/landing.scss",
            "elite_landing/static/src/landing.js",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
    "auto_install": False,
}
