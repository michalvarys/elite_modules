from odoo import SUPERUSER_ID, api

from odoo.addons.varyshop_brand.hooks import keep_website_palette


def migrate(cr, version):
    """Databases from the varyshop/website fork that already have the brand: their websites turned
    purple; put the fork's blue back."""
    keep_website_palette(api.Environment(cr, SUPERUSER_ID, {}))
