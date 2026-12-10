{
    "name": "Varyshop – zařízení pokladen",
    "summary": "Přehled počítačů s aplikací Varyshop POS: online stav, tiskárny, diagnostika, vzdálené připojení přes RustDesk",
    "description": """
The Varyshop POS app on each till reports to Odoo every minute (heartbeat): computer, app version,
point of sale, printers, print queue, recent problems and its RustDesk ID. Odoo lists the devices
with their online state; from a device you can open a RustDesk remote session or send a command
(reload the POS, test prints, send the diagnostics log).
""",
    "version": "18.0.1.0.1",
    "category": "Sales/Point of Sale",
    "author": "Varyshop",
    "website": "https://www.varyshop.eu",
    "license": "LGPL-3",
    "depends": ["point_of_sale"],
    "data": [
        "security/ir.model.access.csv",
        "security/security.xml",
        "views/pos_device_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "varyshop_pos_devices/static/src/rustdesk_connect.js",
        ],
    },
    "installable": True,
}
