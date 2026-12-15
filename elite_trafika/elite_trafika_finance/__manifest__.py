{
    "name": "Elite Trafika - příjmy a výdaje",
    "version": "18.0.1.0.0",
    "category": "Accounting",
    "summary": "Přehled trafiky: prodej z pokladny, ručně zapsané výdaje a kolik zbývá.",
    "description": """
Elite Trafika - příjmy a výdaje
===============================

Aplikace Trafika s přehledem prodeje z pokladny Elite Trafika a výdajů, které se zapisují ručně.
Přepínačem jde ukázat jen prodej, jen výdaje, nebo obojí. Popis je v README.md.
""",
    "author": "Michal Varys",
    "website": "https://www.michalvarys.eu",
    "license": "LGPL-3",
    "depends": ["elite_finance"],
    "data": [
        "security/security.xml",
        "data/unit.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": True,
    "auto_install": False,
}
