from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request


def sitemap_landing(env, rule, qs):
    """List /imi-jack in the sitemap only of the website the page belongs to."""
    page = env["elite.imi.jack.page"].sudo().get_page()
    if page and page.is_shown_on(env["website"].get_current_website()) and (not qs or qs.lower() in "/imi-jack"):
        yield {"loc": "/imi-jack"}


class ImiJackLandingController(http.Controller):
    """Language versions work the Odoo way: /imi-jack, /en/imi-jack, /de/imi-jack, /ru/imi-jack for the
    languages of the website (Web → Nastavení → Jazyky), first visit by the browser language, then the
    frontend_lang cookie."""

    @http.route("/imi-jack", type="http", auth="public", website=True, sitemap=sitemap_landing)
    def landing(self, **kw):
        env = request.env
        page = env["elite.imi.jack.page"].sudo().get_page()
        if not page.is_shown_on(request.website):
            raise NotFound()
        return request.render("elite_imi_jack_landing.landing_page", {
            "ij_page": page,
            "ij_banners": env["elite.imi.jack.banner"].sudo().search([]),
            "ij_restaurants": env["elite.imi.jack.restaurant"].sudo().search([]),
        })
