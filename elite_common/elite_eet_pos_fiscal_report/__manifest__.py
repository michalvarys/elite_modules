{
    "name": "Elite - EET a fiskální platby",
    "version": "18.0.1.0.0",
    "category": "Sales/Point of Sale",
    "summary": "Způsob platby evidovaný v EET je vždy fiskální, aby report pro účetní seděl s EET.",
    "description": """
Elite - EET a fiskální platby
=============================

Propojení modulů elite_eet_pos a elite_pos_fiscal_report: způsob platby se zapnutým „Evidovat v EET“
má vždy zapnuté „Fiskální“ a nejde ho vypnout. Instaluje se sám, když jsou oba moduly.
""",
    "author": "Michal Varys",
    "website": "https://www.michalvarys.eu",
    "license": "LGPL-3",
    "depends": ["elite_eet_pos", "elite_pos_fiscal_report"],
    "data": ["views/pos_payment_method_views.xml"],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
    "auto_install": True,
}
