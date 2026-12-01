from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request


class ImiJackLandingController(http.Controller):
    """The page lives on its own website (imi-jack.elite-company.cz), whose homepage_url shows it on "/".
    Language versions work the Odoo way: /, /en, /de, /ru for the languages of that website, first visit by the
    browser language, then the frontend_lang cookie."""

    # The website homepage already lists "/" in the sitemap; /imi-jack is the same page.
    @http.route("/imi-jack", type="http", auth="public", website=True, sitemap=False)
    def landing(self, **kw):
        env = request.env
        page = env["elite.imi.jack.page"].sudo().get_page()
        if not page.is_shown_on(request.website):
            # Printed QR codes may still point to elite-company.cz/imi-jack: send them to the page's own website.
            if page.website_id.domain:
                return request.redirect(page.website_id.domain + "/", code=301, local=False)
            raise NotFound()
        return request.render("elite_imi_jack_landing.landing_page", {
            "ij_page": page,
            "ij_banners": env["elite.imi.jack.banner"].sudo().search([]),
            "ij_restaurants": env["elite.imi.jack.restaurant"].sudo().search([]),
        })
