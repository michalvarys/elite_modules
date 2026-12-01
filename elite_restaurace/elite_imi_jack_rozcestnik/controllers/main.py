from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request

# Same languages as imi-restaurant.cz and jackgrillbar.cz. URL code -> Odoo language, own name for the switcher.
LANGS = {
    "cs": ("cs_CZ", "Čeština"),
    "en": ("en_US", "English"),
    "de": ("de_DE", "Deutsch"),
    "ru": ("ru_RU", "Русский"),
}
DEFAULT = "cs"


class ImiJackRozcestnikController(http.Controller):
    """The page carries its own language versions (/imi-jack/en ...), so the website that serves it
    does not need these languages switched on; they only have to be installed in the database."""

    def _check_website(self):
        # The database serves other websites too; when the parameter names one, only that one shows the page.
        name = request.env["ir.config_parameter"].sudo().get_param("elite_imi_jack_rozcestnik.website")
        if name and request.website.name != name:
            raise NotFound()

    def _installed(self):
        # English is the source language of the texts, so it renders even when it is switched off.
        installed = {code for code, _name in request.env["res.lang"].get_installed()} | {"en_US"}
        return [code for code, (lang, _name) in LANGS.items() if lang in installed]

    @http.route("/imi-jack", type="http", auth="public", website=True, sitemap=True)
    def rozcestnik(self, **kw):
        """Opened from the QR code: the visitor's browser language decides, Czech when it is none of ours."""
        self._check_website()
        codes = self._installed()
        best = request.httprequest.accept_languages.best_match(codes, default=DEFAULT)
        if best != DEFAULT and best in codes:
            return request.redirect("/imi-jack/%s" % best, code=302, local=True)
        return self._render(DEFAULT if DEFAULT in codes else (codes or [DEFAULT])[0], codes)

    @http.route("/imi-jack/<string:code>", type="http", auth="public", website=True, sitemap=False)
    def rozcestnik_lang(self, code, **kw):
        self._check_website()
        codes = self._installed()
        if code not in codes:
            raise NotFound()
        return self._render(code, codes)

    def _render(self, code, codes):
        lang = LANGS[code][0]
        request.lang = request.env["res.lang"]._get_data(code=lang)
        request.update_context(lang=lang)
        env = request.env
        root = request.httprequest.url_root.rstrip("/")
        return request.render("elite_imi_jack_rozcestnik.rozcestnik_page", {
            "ij_page": env["elite.imi.jack.page"].sudo().get_page(),
            "ij_banners": env["elite.imi.jack.banner"].sudo().search([]),
            "ij_restaurants": env["elite.imi.jack.restaurant"].sudo().search([]),
            "ij_lang": code,
            "ij_langs": [{"code": c, "name": LANGS[c][1], "hreflang": c, "url": "/imi-jack/%s" % c,
                          "abs_url": "%s/imi-jack/%s" % (root, c)} for c in codes],
        })
