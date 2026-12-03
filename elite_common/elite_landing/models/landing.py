import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}")
# Links may lead to another web (http/https) or to a page of this one (/...), never to javascript: and the like.
URL_RE = re.compile(r"(https?://[^\s\"'<>]+|/[^\s\"'<>]*)")


def _check(records, color_fields, url_fields):
    for record in records:
        for name in color_fields:
            value = record[name]
            if value and not COLOR_RE.fullmatch(value):
                raise ValidationError(_("%(field)s: zadejte barvu ve tvaru #RRGGBB, např. #C9A44C.",
                                        field=record._fields[name].string))
        for name in url_fields:
            value = record[name]
            if value and not URL_RE.fullmatch(value):
                raise ValidationError(_("%(field)s: odkaz musí začínat https:// (nebo / pro stránku tohoto webu).",
                                        field=record._fields[name].string))


class EliteLandingBanner(models.Model):
    _name = "elite.landing.banner"
    _description = "Banner na rozcestníku"
    _order = "sequence, id"

    name = fields.Char("Název", required=True,
                       help="Pro vaši orientaci a jako popis obrázku pro nevidomé, když banner nemá nadpis.")
    sequence = fields.Integer("Pořadí", default=10)
    landing_ids = fields.Many2many("elite.landing", "elite_landing_banner_rel", "banner_id", "landing_id", string="Rozcestníky",
                                   help="Na kterých rozcestnících se banner střídá. Jeden banner může být na více.")
    active = fields.Boolean("Zveřejněno", default=True)
    url = fields.Char("Odkaz", translate=True,
                      help="Kam banner po kliknutí vede. Prázdné = banner nejde rozkliknout. "
                           "Každý jazyk může vést jinam.")
    image = fields.Image("Obrázek", max_width=2560, max_height=1440,
                         help="Pozadí banneru nebo celý hotový banner. Doporučeno 2480 × 680 px.")
    image_mobile = fields.Image("Obrázek na mobil", max_width=1440, max_height=1600,
                                help="Nepovinné. Na úzkém displeji se ukáže místo hlavního obrázku. "
                                     "Doporučeno 800 × 860 px.")
    image_background = fields.Boolean("Obrázek jako pozadí", default=True,
                                      help="Vypnuto = obrázek se schová a banner svítí jako lampička v barvě zvýraznění.")
    logo = fields.Image("Logo", max_width=1000, max_height=1000, help="Nepovinné. Ukáže se vpravo, na mobilu nahoře.")
    eyebrow = fields.Char("Nadtitulek", translate=True, help="Malý text nad nadpisem, např. Herní aréna v Karlových Varech.")
    headline = fields.Char("Nadpis", translate=True)
    text = fields.Char("Text", translate=True)
    button_label = fields.Char("Text tlačítka", translate=True)
    background_color = fields.Char("Barva pozadí", default="#0B0B0C", required=True)
    accent_color = fields.Char("Barva zvýraznění", default="#C8E85E", required=True,
                               help="Barva nadtitulku, tlačítka a rámečku.")
    button_text_color = fields.Char("Barva textu tlačítka", default="#0A0A0A", required=True)
    has_text = fields.Boolean(compute="_compute_has_text")

    @api.depends("eyebrow", "headline", "text", "button_label")
    def _compute_has_text(self):
        for banner in self:
            banner.has_text = bool(banner.eyebrow or banner.headline or banner.text or banner.button_label)

    @api.constrains("background_color", "accent_color", "button_text_color", "url")
    def _check_values(self):
        _check(self, ("background_color", "accent_color", "button_text_color"), ("url",))


class EliteLandingCard(models.Model):
    _name = "elite.landing.card"
    _description = "Karta na rozcestníku"
    _order = "sequence, id"

    landing_id = fields.Many2one("elite.landing", "Rozcestník", required=True, ondelete="cascade", index=True)
    name = fields.Char("Název", required=True, help="Velký nápis na kartě, např. IMI.")
    show_name = fields.Boolean("Ukázat název", default=True,
                               help="Vypněte, když logo název už obsahuje (Elite Arena, Trafika, Vet).")
    sequence = fields.Integer("Pořadí", default=10)
    active = fields.Boolean("Zveřejněno", default=True)
    url = fields.Char("Odkaz", required=True, translate=True,
                      help="Web, kam karta vede; pro každý jazyk jeho verze webu.")
    menu_url = fields.Char("Jídelní lístek", translate=True,
                           help="Odkaz na lístek (PDF) pro tlačítko v horní liště. Prázdné = tlačítko se nezobrazí.")
    tagline = fields.Char("Podtitulek", translate=True, help="Např. Asia · Sushi · Restaurant.")
    info = fields.Char("Doplňující řádek", translate=True, help="Např. otevírací doba nebo adresa.")
    button_label = fields.Char("Text tlačítka", translate=True)
    photo = fields.Image("Fotka na pozadí", max_width=1920, max_height=1920,
                         help="Bez fotky karta svítí jako lampička v barvě podtitulku.")
    photo_background = fields.Boolean("Fotka jako pozadí", default=True,
                                      help="Vypnuto = fotka se schová a karta svítí jako lampička v barvě podtitulku.")
    logo = fields.Image("Logo", max_width=1000, max_height=512)
    background_color = fields.Char("Barva pozadí", default="#111111", required=True)
    accent_color = fields.Char("Barva podtitulku", default="#C8E85E", required=True)
    button_color = fields.Char("Barva tlačítka", default="#C8E85E", required=True)
    button_text_color = fields.Char("Barva textu tlačítka", default="#0A0A0A", required=True)

    @api.constrains("background_color", "accent_color", "button_color", "button_text_color", "url", "menu_url")
    def _check_values(self):
        _check(self, ("background_color", "accent_color", "button_color", "button_text_color"), ("url", "menu_url"))


class EliteLanding(models.Model):
    _name = "elite.landing"
    _description = "Rozcestník"
    _order = "website_id, id"

    name = fields.Char("Nadpis v záhlaví", required=True, help="Např. IMI & JACK nebo ELITE.")
    website_id = fields.Many2one(
        "website", "Web", required=True, ondelete="cascade",
        help="Rozcestník je domovská stránka (/) tohoto webu, ve všech jeho jazycích.")
    title = fields.Char("Titulek stránky", translate=True, help="Název v záložce prohlížeče a ve vyhledávačích.")
    meta_description = fields.Char("Popis pro vyhledávače", translate=True)
    footer_text = fields.Char("Text v patičce", translate=True, help="Ukáže se za © v patičce, např. IMI & Jack · Zeyerova 952/1.")
    parent_id = fields.Many2one(
        "elite.landing", "Hlavní rozcestník", ondelete="set null",
        help="Nad patičkou se ukáže odkaz zpět na tento rozcestník (IMI & Jack → Elite).")
    parent_label = fields.Char("Text odkazu zpět", translate=True, help="Prázdné = název hlavního rozcestníku.")
    banner_interval = fields.Integer("Střídání bannerů (s)", default=5, required=True)
    card_ids = fields.One2many("elite.landing.card", "landing_id", "Karty")
    banner_ids = fields.Many2many("elite.landing.banner", "elite_landing_banner_rel", "landing_id", "banner_id", "Bannery")

    partner_active = fields.Boolean("Ukázat partnera", help="Medailon mezi dvěma kartami (Coca-Cola na IMI & Jack).")
    partner_label = fields.Char("Nadpis nad logem", default="Partner", translate=True)
    partner_name = fields.Char("Název partnera", help="Ukáže se, dokud není nahrané logo, a jako popis loga pro nevidomé.")
    partner_logo = fields.Image("Logo partnera", max_width=1000, max_height=1000,
                                help="Nejlépe PNG s průhledným pozadím, na šířku.")
    partner_url = fields.Char("Odkaz partnera", translate=True, help="Stránka, kterou dodá partner. Prázdné = logo nejde rozkliknout.")
    partner_background = fields.Char("Barva pozadí medailonu", default="#0A0A0A", required=True)
    partner_border = fields.Char("Barva rámečku medailonu", default="#C9A44C", required=True)

    _sql_constraints = [
        ("website_uniq", "unique(website_id)", "Každý web může mít jen jeden rozcestník."),
    ]

    @api.constrains("banner_interval")
    def _check_interval(self):
        if any(not 2 <= landing.banner_interval <= 30 for landing in self):
            raise ValidationError(_("Bannery se mohou střídat po 2 až 30 sekundách."))

    @api.constrains("partner_background", "partner_border", "partner_url")
    def _check_values(self):
        _check(self, ("partner_background", "partner_border"), ("partner_url",))

    @api.constrains("parent_id")
    def _check_parent(self):
        if any(landing.parent_id == landing for landing in self):
            raise ValidationError(_("Rozcestník nemůže odkazovat sám na sebe."))

    def _home_url(self, lang_code):
        """The address of this landing page in the given language: its website's domain + the language prefix,
        as Odoo builds it (no prefix for the default language, Czech if the language is not on that website)."""
        self.ensure_one()
        website = self.website_id
        lang = website.language_ids.filtered(lambda l: l.code == lang_code)
        path = "/%s" % lang.url_code if lang and lang != website.default_lang_id else "/"
        return (website.domain or "") + path

    @api.model
    def _for_website(self, website):
        return self.search([("website_id", "=", website.id)], limit=1)

    def action_open(self):
        """Open the landing page on its website's domain (or on the current one while the website has none)."""
        self.ensure_one()
        return {"type": "ir.actions.act_url", "url": (self.website_id.domain or "") + "/", "target": "new"}
