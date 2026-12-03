from odoo import http
from odoo.http import request

from odoo.addons.website.controllers.main import Website


class LandingWebsite(Website):
    """A website with a landing page (elite.landing) shows it as its homepage "/".
    Language versions work the Odoo way: /, /en, /de, /ru for the languages of that website, first visit by the
    browser language, then the frontend_lang cookie. Websites without a landing page keep their usual homepage."""

    @http.route()
    def index(self, **kw):
        landing = request.env["elite.landing"].sudo()._for_website(request.website)
        if landing:
            return self._render_landing(landing)
        return super().index(**kw)

    def _render_landing(self, landing):
        return request.render("elite_landing.landing_page", {
            "landing": landing,
            "banners": landing.banner_ids.filtered("active").sorted(lambda b: (b.sequence, b.id)),
            "cards": landing.card_ids.filtered("active"),
            "parent_url": landing.parent_id and landing.parent_id._home_url(request.lang.code),
        })

    @http.route("/imi-jack", type="http", auth="public", website=True, sitemap=False)
    def imi_jack(self, **kw):
        """The first address of the IMI & Jack landing, possibly printed on QR codes: always lead to its website."""
        landing = request.env.ref("elite_landing.landing_imi_jack", raise_if_not_found=False)
        landing = landing and landing.sudo()
        if not landing:
            raise request.not_found()
        if landing.website_id == request.website:
            return request.redirect("/", code=301)
        if landing.website_id.domain:
            return request.redirect(landing.website_id.domain + "/", code=301, local=False)
        return self._render_landing(landing)
