import base64

from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tools.misc import file_open


@tagged("post_install", "-at_install")
class TestRozcestnikData(TransactionCase):

    def test_default_content(self):
        page = self.env["elite.imi.jack.page"].get_page()
        self.assertEqual(page, self.env.ref("elite_imi_jack_rozcestnik.page_main"))
        self.assertTrue(page.partner_active)
        restaurants = self.env.ref("elite_imi_jack_rozcestnik.restaurant_imi") | \
            self.env.ref("elite_imi_jack_rozcestnik.restaurant_jack")
        self.assertEqual(restaurants.mapped("url"), ["https://www.imi-restaurant.cz/en", "https://www.jackgrillbar.cz/en"])
        for rest in restaurants:
            self.assertTrue(rest.photo and rest.logo, rest.name)
        self.assertTrue(self.env.ref("elite_imi_jack_rozcestnik.banner_trafika").image)

    def test_colors_and_links_are_checked(self):
        banner = self.env.ref("elite_imi_jack_rozcestnik.banner_arena")
        for values in ({"accent_color": "red"}, {"accent_color": "#12345"}, {"url": "javascript:alert(1)"},
                       {"url": "www.example.com"}, {"url": "https://a.cz/\" onmouseover=\"x"}):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                banner.write(values)
        banner.write({"url": "/katalog", "accent_color": "#abcdef"})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.env["elite.imi.jack.page"].get_page().partner_url = "ftp://x"
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.env["elite.imi.jack.page"].get_page().banner_interval = 1

    def test_has_text(self):
        banner = self.env["elite.imi.jack.banner"].create({"name": "Jen obrázek"})
        self.assertFalse(banner.has_text)
        banner.headline = "Léto"
        self.assertTrue(banner.has_text)


@tagged("post_install", "-at_install")
class TestRozcestnikPage(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        langs = ["cs_CZ", "de_DE", "ru_RU"]
        for lang in langs:
            cls.env["res.lang"]._activate_lang(lang)
        cls.env["ir.module.module"]._load_module_terms(["elite_imi_jack_rozcestnik"], langs, overwrite=True)

    def setUp(self):
        super().setUp()
        self.env["ir.config_parameter"].sudo().set_param("elite_imi_jack_rozcestnik.website", "")
        self.page = self.env["elite.imi.jack.page"].get_page()

    def _html(self, url="/imi-jack", headers=None):
        response = self.url_open(url, headers=headers, allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        return response.text

    def test_czech_by_default_with_menus_and_languages(self):
        html = self._html()
        self.assertIn('lang="cs-CZ"', html)
        for text in ("Jídelní lístek", 'href="https://www.imi-restaurant.cz/web/content/8377"',
                     'href="https://www.jackgrillbar.cz/web/content/4721"', 'href="https://www.imi-restaurant.cz/"',
                     "Po–Čt 11–22", 'href="/imi-jack/en"', 'href="/imi-jack/de"', 'href="/imi-jack/ru"',
                     'hreflang="ru"'):
            self.assertIn(text, html)

    def test_browser_language_redirects(self):
        response = self.url_open("/imi-jack", headers={"Accept-Language": "de-DE,de;q=0.9,en;q=0.5"},
                                 allow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/imi-jack/de"))
        self.assertIn('lang="cs-CZ"', self._html(headers={"Accept-Language": "cs-CZ,cs;q=0.9"}))
        self.assertIn('lang="cs-CZ"', self._html(headers={"Accept-Language": "pl-PL"}))

    def test_language_versions(self):
        expected = {
            "en": ("en-US", "Menu", "Where performance meets experience.", "https://www.jackgrillbar.cz/en"),
            "de": ("de-DE", "Speisekarte", "Wo Leistung auf Erlebnis trifft.", "https://www.jackgrillbar.cz/de"),
            "ru": ("ru-RU", "Меню", "Стейки · Бургеры · Виски-бар", "https://www.jackgrillbar.cz/ru"),
            "cs": ("cs-CZ", "Jídelní lístek", "Kde výkon potkává zážitek.", "https://www.jackgrillbar.cz/"),
        }
        for code, texts in expected.items():
            html = self._html("/imi-jack/%s" % code)
            self.assertIn('lang="%s"' % texts[0], html, code)
            for text in texts[1:]:
                self.assertIn(text, html, code)
        self.assertEqual(self.url_open("/imi-jack/pl").status_code, 404)

    def test_menu_button_hidden_without_link(self):
        self.env.ref("elite_imi_jack_rozcestnik.restaurant_imi").with_context(lang="cs_CZ").menu_url = False
        html = self._html("/imi-jack/cs")
        self.assertNotIn("web/content/8377", html)
        self.assertIn("web/content/4721", html)

    def test_page_shows_banners_cards_and_partner(self):
        html = self._html()
        for text in ("Kde výkon potkává zážitek.", "Jak když tě trefí na bradu.", "https://www.imi-restaurant.cz/",
                     "https://www.jackgrillbar.cz/", "Steaky · Burgery · Whiskey bar", "o_ij_partner",
                     "Coca-Cola", "o_ij_prev"):
            self.assertIn(text, html)
        # Without a link the medallion is not clickable; the page's own header and footer replace the website ones.
        self.assertNotIn('rel="sponsored noopener"', html)
        self.assertNotIn('id="top"', html)

    def test_partner_logo_and_link(self):
        with file_open("elite_imi_jack_rozcestnik/static/src/img/arena-logo.png", "rb") as f:
            logo = base64.b64encode(f.read())
        self.page.write({"partner_logo": logo, "partner_url": "https://www.coca-cola.com/cz/cs",
                         "partner_name": "Coca-Cola Zero Zero"})
        html = self._html()
        self.assertIn('href="https://www.coca-cola.com/cz/cs"', html)
        self.assertIn("/web/image/elite.imi.jack.page/%s/partner_logo" % self.page.id, html)
        self.assertIn('alt="Coca-Cola Zero Zero"', html)
        # The logo must load for a visitor who is not logged in.
        self.assertEqual(self.url_open("/web/image/elite.imi.jack.page/%s/partner_logo" % self.page.id).status_code,
                         200)

    def test_hidden_banner_and_partner(self):
        self.env.ref("elite_imi_jack_rozcestnik.banner_trafika").active = False
        self.page.partner_active = False
        html = self._html()
        self.assertNotIn("Jak když tě trefí na bradu.", html)
        self.assertNotIn("o_ij_prev", html)  # one banner left: no arrows
        self.assertNotIn('class="o_ij_partner"', html)

    def test_other_website_gets_404(self):
        self.env["ir.config_parameter"].sudo().set_param("elite_imi_jack_rozcestnik.website", "Nějaký jiný web")
        self.assertEqual(self.url_open("/imi-jack").status_code, 404)
