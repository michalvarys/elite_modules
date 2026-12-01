from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request


class ImiJackLandingController(http.Controller):
    """Language versions work the Odoo way: /imi-jack, /en/imi-jack, /de/imi-jack, /ru/imi-jack for the
    languages of the website (Web → Nastavení → Jazyky), first visit by the browser language, then the
    frontend_lang cookie."""

    @http.route("/imi-jack", type="http", auth="public", website=True, sitemap=True)
    def landing(self, **kw):
        # The database serves other websites too; when the parameter names one, only that one shows the page.
        name = request.env["ir.config_parameter"].sudo().get_param("elite_imi_jack_landing.website")
        if name and request.website.name != name:
            raise NotFound()
        env = request.env
        return request.render("elite_imi_jack_landing.landing_page", {
            "ij_page": env["elite.imi.jack.page"].sudo().get_page(),
            "ij_banners": env["elite.imi.jack.banner"].sudo().search([]),
            "ij_restaurants": env["elite.imi.jack.restaurant"].sudo().search([]),
        })
