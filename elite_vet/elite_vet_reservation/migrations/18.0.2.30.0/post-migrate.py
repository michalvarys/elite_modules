"""New texts of existing views (booking page: doctors booked only through the reception, the
reservation form: Odpárovat, …) get their translations, also on the website's copy of the booking
page, which -u never translates; hand-made ones stay (i18n_fill.py). The outdated .pot made Odoo
drop every PO entry missing in it as obsolete - it is regenerated in the same change."""
from odoo import SUPERUSER_ID, api

from odoo.addons.elite_vet_reservation.i18n_fill import fill_missing_term_translations


def migrate(cr, version):
    fill_missing_term_translations(api.Environment(cr, SUPERUSER_ID, {}), "elite_vet_reservation")
