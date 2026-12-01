from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request


class ImiJackRozcestnikController(http.Controller):

    @http.route("/imi-jack", type="http", auth="public", website=True, sitemap=True)
    def rozcestnik(self, **kw):
        # The database serves other websites too; when the parameter names one, only that one shows the page.
        name = request.env["ir.config_parameter"].sudo().get_param("elite_imi_jack_rozcestnik.website")
        if name and request.website.name != name:
            raise NotFound()
        env = request.env
        return request.render("elite_imi_jack_rozcestnik.rozcestnik_page", {
            "ij_page": env["elite.imi.jack.page"].sudo().get_page(),
            "ij_banners": env["elite.imi.jack.banner"].sudo().search([]),
            "ij_restaurants": env["elite.imi.jack.restaurant"].sudo().search([]),
        })
