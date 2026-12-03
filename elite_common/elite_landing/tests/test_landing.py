import base64

from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tools.misc import file_open, mute_logger

from odoo.addons.elite_landing import post_init_hook

IMI_JACK_DOMAIN = "https://imi-jack.elite-company.cz"
COMPANY_DOMAIN = "https://www.elite-company.cz"


@tagged("post_install", "-at_install")
class TestLandingData(TransactionCase):

    def test_default_content(self):
        imi_jack = self.env.ref("elite_landing.landing_imi_jack")
        company = self.env.ref("elite_landing.landing_company")
        self.assertEqual(imi_jack.website_id.domain, IMI_JACK_DOMAIN)
        self.assertEqual(company.website_id.domain, COMPANY_DOMAIN)
        for landing in imi_jack | company:
            self.assertEqual(landing.website_id.default_lang_id.code, "cs_CZ")
            self.assertEqual(set(landing.website_id.language_ids.mapped("code")), {"cs_CZ", "en_US", "de_DE", "ru_RU"})
            self.assertEqual(landing.banner_ids.mapped("name"), ["Elite Arena", "Elite Trafika", "Elite Vet"])
            self.assertEqual(self.env["elite.landing"]._for_website(landing.website_id), landing)
        self.assertTrue(imi_jack.partner_active)
        self.assertTrue(imi_jack.partner_logo)
        self.assertFalse(company.partner_active)
        self.assertEqual(imi_jack.card_ids.mapped("url"), ["https://www.imi-restaurant.cz/en", "https://www.jackgrillbar.cz/en"])
        self.assertEqual(company.card_ids.mapped("name"), ["IMI & JACK", "Elite Arena", "Elite Trafika", "Elite Vet"])
        for card in imi_jack.card_ids:
            self.assertTrue(card.photo and card.logo, card.name)
        # The company landing has one style for all cards: no photo, the logo above the name.
        for card in company.card_ids:
            self.assertFalse(card.photo, card.name)
            self.assertTrue(card.logo and card.show_name, card.name)

    def test_company_domain_only_when_free(self):
        website = self.env.ref("elite_landing.website_company")
        website.domain = False
        self.env.flush_all()
        other = self.env["website"].create({"name": "Elite Trafika", "domain": COMPANY_DOMAIN})
        with mute_logger("odoo.addons.elite_landing"):
            post_init_hook(self.env)
        self.assertFalse(website.domain)
        other.domain = "https://www.elite-trafika.cz"
        post_init_hook(self.env)
        self.assertEqual(website.domain, COMPANY_DOMAIN)

    def test_one_landing_per_website(self):
        with self.assertRaises(Exception), mute_logger("odoo.sql_db"), self.env.cr.savepoint():
            self.env["elite.landing"].create({
                "name": "Druhý", "website_id": self.env.ref("elite_landing.website_company").id})

    def test_colors_and_links_are_checked(self):
        banner = self.env.ref("elite_landing.banner_arena")
        for values in ({"accent_color": "red"}, {"accent_color": "#12345"}, {"url": "javascript:alert(1)"},
                       {"url": "www.example.com"}, {"url": "https://a.cz/\" onmouseover=\"x"}):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                banner.write(values)
        banner.write({"url": "/katalog", "accent_color": "#abcdef"})
        card = self.env.ref("elite_landing.card_vet")
        for values in ({"background_color": "blue"}, {"url": "ftp://x"}):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                card.write(values)
        landing = self.env.ref("elite_landing.landing_imi_jack")
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            landing.partner_url = "ftp://x"
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            landing.banner_interval = 1

    def test_has_text(self):
        banner = self.env["elite.landing.banner"].create({"name": "Jen obrázek"})
        self.assertFalse(banner.has_text)
        banner.headline = "Léto"
        self.assertTrue(banner.has_text)


@tagged("post_install", "-at_install")
class TestLandingPage(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        langs = ["cs_CZ", "de_DE", "ru_RU"]
        cls.env["ir.module.module"]._load_module_terms(["elite_landing"], langs, overwrite=True)
        cls.imi_jack = cls.env.ref("elite_landing.landing_imi_jack")
        cls.company = cls.env.ref("elite_landing.landing_company")

    def setUp(self):
        super().setUp()
        self._visit(self.imi_jack)

    def _visit(self, landing):
        """Requests of the test go to the website of `landing`, as if opened on its domain."""
        self.imi_jack.website_id.domain = IMI_JACK_DOMAIN
        self.company.website_id.domain = COMPANY_DOMAIN
        self.env.flush_all()  # domains are unique: free the test one before it is given away
        if landing:
            landing.website_id.domain = self.base_url()

    def _html(self, url="/", headers=None):
        # A Czech visitor without a language picked before (no frontend_lang cookie).
        self.opener.cookies.set("frontend_lang", None)
        response = self.url_open(url, headers=headers or {"Accept-Language": "cs-CZ,cs;q=0.9"}, allow_redirects=False)
        self.assertEqual(response.status_code, 200, (url, response.headers.get("Location")))
        return response.text

    def test_browser_language_picks_version(self):
        """Odoo's own detection: the first visit follows the browser, then the cookie."""
        self.opener.cookies.set("frontend_lang", None)
        response = self.url_open("/", headers={"Accept-Language": "de-DE,de;q=0.9"}, allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.headers["Location"].rstrip("/").endswith("/de"))

    def test_czech_by_default_with_menus_and_languages(self):
        html = self._html()
        self.assertIn('lang="cs-CZ"', html)
        self.assertIn("<title>IMI &amp; Jack Grill Bar · Karlovy Vary", html)
        for text in ("Otevřeno každý den.", 'href="https://www.elite-vet.cz/rezervacni-system"', "Jídelní lístek",
                     'href="https://www.imi-restaurant.cz/web/content/8377"',
                     'href="https://www.jackgrillbar.cz/web/content/4721"', 'href="https://www.imi-restaurant.cz/"',
                     "Po–Čt 11–22", "js_change_lang", 'href="/en"', 'href="/de"', 'href="/ru"', 'hreflang="ru"'):
            self.assertIn(text, html)

    def test_language_versions(self):
        expected = {
            "/en": ("en-US", "Menu", "Where performance meets experience.", "https://www.jackgrillbar.cz/en"),
            "/de": ("de-DE", "Speisekarte", "Wo Leistung auf Erlebnis trifft.", "https://www.jackgrillbar.cz/de"),
            "/ru": ("ru-RU", "Меню", "Стейки · Бургеры · Виски-бар", "https://www.jackgrillbar.cz/ru"),
            "/": ("cs-CZ", "Jídelní lístek", "Kde výkon potkává zážitek.", "https://www.jackgrillbar.cz/"),
        }
        for url, texts in expected.items():
            html = self._html(url)
            self.assertIn('lang="%s"' % texts[0], html, url)
            for text in texts[1:]:
                self.assertIn(text, html, url)
            # The switcher on every version leads to the other versions, never to an unknown prefix.
            self.assertNotIn("/en_US", html, url)
            for other in ("/en", "/de", "/ru"):
                self.assertIn('href="%s"' % other, html, url)

    def test_switching_language_the_odoo_way(self):
        """A click on a language goes through /website/lang/<code>, which sets the cookie and redirects."""
        self._html("/de")
        response = self.url_open("/website/lang/ru?r=/ru", allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.headers["Location"].endswith("/ru"))
        self.assertEqual(self.opener.cookies.get("frontend_lang"), "ru_RU")
        response = self.url_open("/website/lang/cs_CZ?r=/cs_CZ")
        self.assertIn('lang="cs-CZ"', response.text)

    def test_menu_button_hidden_without_link(self):
        self.env.ref("elite_landing.restaurant_imi").with_context(lang="cs_CZ").menu_url = False
        html = self._html()
        self.assertNotIn("web/content/8377", html)
        self.assertIn("web/content/4721", html)

    def test_imi_jack_cards_and_partner(self):
        html = self._html()
        for text in ("Kde výkon potkává zážitek.", "Jak když tě trefí na bradu.", "https://www.imi-restaurant.cz/",
                     "https://www.jackgrillbar.cz/", "Steaky · Burgery · Whiskey bar", "o_lp_partner",
                     'alt="Coca-Cola Zero Zero"', "o_lp_prev"):
            self.assertIn(text, html)
        self.assertNotIn("o_lp_cards_many", html)
        # Without a link the medallion is not clickable; the page's own header and footer replace the website ones.
        self.assertNotIn('rel="sponsored noopener"', html)
        self.assertNotIn('id="top"', html)
        self.assertIn("/web/image/elite.landing/%s/partner_logo" % self.imi_jack.id, html)

    def test_back_link_and_footer(self):
        """IMI & Jack leads back to the Elite landing on its domain, in the visitor's language; both have the
        footer of the restaurant websites."""
        html = self._html()
        self.assertIn('<a class="o_lp_back_link" href="%s/">' % COMPANY_DOMAIN, html)
        self.assertIn("Zpět na rozcestník Elite", html)
        self.assertIn("© IMI &amp; Jack · Zeyerova 952/1, Karlovy Vary", html)
        self.assertIn('href="https://www.michalvarys.eu/chytil-jste-se-do-site"', html)
        self.assertIn('href="https://www.varyshop.cz/jak-vypada-nas-system"', html)
        self.assertIn("běží na", html)
        html = self._html("/de")
        self.assertIn('<a class="o_lp_back_link" href="%s/de">' % COMPANY_DOMAIN, html)
        self.assertIn("läuft auf", html)
        # The Elite landing is the top one: footer, no way back.
        self._visit(self.company)
        html = self._html()
        self.assertNotIn("o_lp_back_link", html)
        self.assertIn("© Elite · Karlovy Vary", html)
        self.assertIn('href="https://www.varyshop.cz/jak-vypada-nas-system"', html)
        with self.assertRaises(ValidationError):
            self.company.parent_id = self.company

    def test_partner_logo_and_link(self):
        with file_open("elite_landing/static/src/img/arena-logo.png", "rb") as f:
            logo = base64.b64encode(f.read())
        self.imi_jack.write({"partner_logo": logo, "partner_url": "https://www.coca-cola.com/cz/cs",
                             "partner_name": "Coca-Cola Zero Zero"})
        html = self._html()
        self.assertIn('href="https://www.coca-cola.com/cz/cs"', html)
        self.assertIn("/web/image/elite.landing/%s/partner_logo" % self.imi_jack.id, html)
        self.assertIn('alt="Coca-Cola Zero Zero"', html)
        # The logo must load for a visitor who is not logged in.
        self.assertEqual(self.url_open("/web/image/elite.landing/%s/partner_logo" % self.imi_jack.id).status_code, 200)

    def test_hidden_banner_and_partner(self):
        (self.env.ref("elite_landing.banner_trafika") | self.env.ref("elite_landing.banner_vet")).active = False
        self.imi_jack.partner_active = False
        html = self._html()
        self.assertNotIn("Jak když tě trefí na bradu.", html)
        self.assertNotIn("o_lp_prev", html)  # one banner left: no arrows
        self.assertNotIn('class="o_lp_partner"', html)

    def test_lamp_instead_of_photo(self):
        """Switching the photo off keeps it stored, the card or banner then shines like a lamp."""
        html = self._html()
        self.assertEqual(html.count("o_lp_card_bg"), 2)
        self.assertNotIn("o_lp_card_plain o_lp_lamp", html)
        imi_card = self.imi_jack.card_ids[0]
        imi_card.photo_background = False
        trafika = self.env.ref("elite_landing.banner_trafika")
        trafika.image_background = False
        html = self._html()
        self.assertTrue(imi_card.photo)
        self.assertEqual(html.count("o_lp_card_bg"), 1)
        self.assertEqual(html.count("o_lp_card o_lp_card_plain o_lp_lamp"), 1)
        self.assertNotIn("/web/image/elite.landing.card/%s/photo" % imi_card.id, html)
        self.assertNotIn("/web/image/elite.landing.banner/%s/image" % trafika.id, html)
        self.assertIn('class="o_lp_slide  o_lp_slide_text o_lp_lamp" aria-label="Elite Trafika"', html)

    def test_company_landing(self):
        self._visit(self.company)
        html = self._html()
        self.assertIn("<title>Elite · Karlovy Vary", html)
        self.assertIn("o_lp_cards_many", html)
        self.assertIn("--lp-cols: 4", html)
        for text in ('href="https://imi-jack.elite-company.cz/"', 'href="https://www.elite-arena.cz/"',
                     'href="https://www.elite-trafika.cz/"', 'href="https://www.elite-vet.cz/"',
                     "Vybrat restauraci", "Kde výkon potkává zážitek."):
            self.assertIn(text, html)
        # No partner and no menu buttons. All cards in one style: logo and name on a glow, no photo.
        self.assertNotIn('class="o_lp_partner"', html)
        self.assertNotIn("o_lp_menus", html)
        for name in ("IMI &amp; JACK", "Elite Arena", "Elite Trafika", "Elite Vet"):
            self.assertIn('<p class="o_lp_card_name">%s</p>' % name, html)
        self.assertEqual(html.count("o_lp_card o_lp_card_plain o_lp_lamp"), 4)
        self.assertNotIn("o_lp_card_bg", html)
        self.assertEqual(html.count('class="o_lp_card_logo"'), 4)
        html = self._html("/de")
        for text in ('href="https://imi-jack.elite-company.cz/de"', 'href="https://www.elite-arena.cz/de"',
                     'href="https://www.elite-trafika.cz/"', 'href="https://www.elite-vet.cz/de"', "Tierklinik"):
            self.assertIn(text, html)

    def test_old_imi_jack_address(self):
        cs = {"Accept-Language": "cs-CZ,cs;q=0.9"}
        self.opener.cookies.set("frontend_lang", None)
        # On its own website /imi-jack is the homepage.
        response = self.url_open("/imi-jack", headers=cs, allow_redirects=False)
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response.headers["Location"].endswith("/"))
        # elite-company.cz/imi-jack (from a printed QR code) leads to the IMI & Jack website.
        self._visit(self.company)
        response = self.url_open("/imi-jack", headers=cs, allow_redirects=False)
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response.headers["Location"], IMI_JACK_DOMAIN + "/")
        # While that website has no domain yet, the page shows right there.
        self.imi_jack.website_id.domain = False
        self.assertIn("Steaky · Burgery · Whiskey bar", self._html("/imi-jack"))

    def test_website_without_landing_keeps_its_homepage(self):
        self._visit(None)
        self.env.flush_all()
        self.env.ref("website.default_website").domain = self.base_url()
        response = self.url_open("/", allow_redirects=False)
        self.assertNotIn("o_lp_cards", response.text)
