import base64

from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tools.misc import file_open


@tagged("post_install", "-at_install")
class TestLandingData(TransactionCase):

    def test_default_content(self):
        page = self.env["elite.imi.jack.page"].get_page()
        self.assertEqual(page, self.env.ref("elite_imi_jack_landing.page_main"))
        self.assertTrue(page.partner_active)
        restaurants = self.env.ref("elite_imi_jack_landing.restaurant_imi") | \
            self.env.ref("elite_imi_jack_landing.restaurant_jack")
        self.assertEqual(restaurants.mapped("url"), ["https://www.imi-restaurant.cz/en", "https://www.jackgrillbar.cz/en"])
        for rest in restaurants:
            self.assertTrue(rest.photo and rest.logo, rest.name)
        self.assertTrue(self.env.ref("elite_imi_jack_landing.banner_trafika").image)
        vet = self.env.ref("elite_imi_jack_landing.banner_vet")
        self.assertTrue(vet.image and vet.logo)

    def test_colors_and_links_are_checked(self):
        banner = self.env.ref("elite_imi_jack_landing.banner_arena")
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
class TestLandingPage(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        langs = ["cs_CZ", "de_DE", "ru_RU"]
        for lang in langs + ["en_US"]:
            cls.env["res.lang"]._activate_lang(lang)
        cls.env["ir.module.module"]._load_module_terms(["elite_imi_jack_landing"], langs, overwrite=True)
        # Requests of the test go to the module's own website, as visitors of imi-jack.elite-company.cz do.
        cls.website = cls.env.ref("elite_imi_jack_landing.website_imi_jack")
        cls.website_domain = cls.website.domain
        cls.website.domain = cls.base_url()

    def setUp(self):
        super().setUp()
        self.page = self.env["elite.imi.jack.page"].get_page()

    def _html(self, url="/imi-jack", headers=None):
        # A Czech visitor without a language picked before (no frontend_lang cookie).
        self.opener.cookies.set("frontend_lang", None)
        response = self.url_open(url, headers=headers or {"Accept-Language": "cs-CZ,cs;q=0.9"}, allow_redirects=False)
        self.assertEqual(response.status_code, 200, (url, response.headers.get("Location")))
        return response.text

    def test_browser_language_picks_version(self):
        """Odoo's own detection: the first visit follows the browser, then the cookie."""
        self.opener.cookies.set("frontend_lang", None)
        response = self.url_open("/imi-jack", headers={"Accept-Language": "de-DE,de;q=0.9"}, allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.headers["Location"].endswith("/de/imi-jack"))

    def test_czech_by_default_with_menus_and_languages(self):
        html = self._html()
        self.assertIn('lang="cs-CZ"', html)
        for text in ("Otevřeno každý den.", 'href="https://www.elite-vet.cz/rezervacni-system"', "Jídelní lístek", 'href="https://www.imi-restaurant.cz/web/content/8377"',
                     'href="https://www.jackgrillbar.cz/web/content/4721"', 'href="https://www.imi-restaurant.cz/"',
                     "Po–Čt 11–22", "js_change_lang", 'href="/en/imi-jack"', 'href="/de/imi-jack"',
                     'href="/ru/imi-jack"', 'hreflang="ru"'):
            self.assertIn(text, html)

    def test_language_versions(self):
        expected = {
            "/en/imi-jack": ("en-US", "Menu", "Where performance meets experience.", "https://www.jackgrillbar.cz/en"),
            "/de/imi-jack": ("de-DE", "Speisekarte", "Wo Leistung auf Erlebnis trifft.", "https://www.jackgrillbar.cz/de"),
            "/ru/imi-jack": ("ru-RU", "Меню", "Стейки · Бургеры · Виски-бар", "https://www.jackgrillbar.cz/ru"),
            "/imi-jack": ("cs-CZ", "Jídelní lístek", "Kde výkon potkává zážitek.", "https://www.jackgrillbar.cz/"),
        }
        for url, texts in expected.items():
            html = self._html(url)
            self.assertIn('lang="%s"' % texts[0], html, url)
            for text in texts[1:]:
                self.assertIn(text, html, url)
            # The switcher on every version leads to the other versions, never to an unknown prefix.
            self.assertNotIn("/en_US/imi-jack", html, url)
            for other in ("/en/imi-jack", "/de/imi-jack", "/ru/imi-jack"):
                self.assertIn('href="%s"' % other, html, url)

    def test_switching_language_the_odoo_way(self):
        """A click on a language goes through /website/lang/<code>, which sets the cookie and redirects."""
        self._html("/de/imi-jack")
        response = self.url_open("/website/lang/ru?r=/ru/imi-jack", allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.headers["Location"].endswith("/ru/imi-jack"))
        self.assertEqual(self.opener.cookies.get("frontend_lang"), "ru_RU")
        response = self.url_open("/website/lang/cs_CZ?r=/cs_CZ/imi-jack")
        self.assertIn('lang="cs-CZ"', response.text)
        self.assertTrue(response.url.endswith("/imi-jack"))

    def test_menu_button_hidden_without_link(self):
        self.env.ref("elite_imi_jack_landing.restaurant_imi").with_context(lang="cs_CZ").menu_url = False
        html = self._html()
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
        with file_open("elite_imi_jack_landing/static/src/img/arena-logo.png", "rb") as f:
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
        (self.env.ref("elite_imi_jack_landing.banner_trafika") | self.env.ref("elite_imi_jack_landing.banner_vet")).active = False
        self.page.partner_active = False
        html = self._html()
        self.assertNotIn("Jak když tě trefí na bradu.", html)
        self.assertNotIn("o_ij_prev", html)  # one banner left: no arrows
        self.assertNotIn('class="o_ij_partner"', html)

    def test_own_website(self):
        self.assertEqual(self.page.website_id, self.website)
        self.assertEqual(self.website_domain, "https://imi-jack.elite-company.cz")
        self.assertEqual(self.website.default_lang_id.code, "cs_CZ")
        self.assertEqual(set(self.website.language_ids.mapped("code")), {"cs_CZ", "en_US", "de_DE", "ru_RU"})
        # The homepage of the website is the landing page, in every language.
        self.assertIn("Kde výkon potkává zážitek.", self._html("/"))
        self.assertIn("Where performance meets experience.", self._html("/en"))

    def test_other_website_redirects_to_own_domain(self):
        # elite-company.cz/imi-jack (from a printed QR code) leads to the page's own website.
        self.website.domain = "https://imi-jack.elite-company.cz"
        response = self.url_open("/imi-jack", allow_redirects=False)
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response.headers["Location"], "https://imi-jack.elite-company.cz/")
        self.page.website_id = self.env["website"].create({"name": "Bez domény"})
        self.assertEqual(self.url_open("/imi-jack").status_code, 404)

    def test_empty_website_means_all(self):
        self.page.website_id = False
        self.assertTrue(self.page.is_shown_on(self.env["website"].create({"name": "Jiný web"})))
        self.assertEqual(self.url_open("/imi-jack").status_code, 200)
