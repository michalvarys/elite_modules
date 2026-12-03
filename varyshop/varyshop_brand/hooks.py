import logging
import re

from odoo.tools.misc import file_open

from .brand import NAME

_logger = logging.getLogger(__name__)

APP_NAME_PARAM = "web.web_app_name"

# Default website colour ($o-enterprise-color) of the Odoo the database runs on.
ODOO_WEBSITE_COLOR = "#714b67"
FORK_WEBSITE_COLOR = "#6ea8fe"  # varyshop/website fork (release-1.x)
FORK_PALETTE_XMLID = "varyshop_brand.asset_website_palette_fork"
FORK_PALETTE_PATH = "varyshop_brand/static/src/scss/website_palette_fork.scss"
BRAND_VARIABLES_PATH = "varyshop_brand/static/src/scss/primary_variables.scss"


def base_website_color():
    """$o-enterprise-color default of the running Odoo (the first colour of the default website palette)."""
    with file_open("web/static/src/scss/primary_variables.scss") as f:
        match = re.search(r"\$o-enterprise-color:\s*(#[0-9a-fA-F]{3,6})", f.read())
    return match.group(1).lower() if match else None


def keep_website_palette(env, base_color=None):
    """The brand recolours $o-enterprise-color, which also feeds the default website palette, so the
    palette is pinned back in primary_variables.scss to Odoo's purple. On the varyshop/website fork the
    websites were blue: there an extra stylesheet pins the fork's colour instead. Runs at install and
    in the 18.0.1.0.1 migration; a database first installed on the fork keeps the blue for good."""
    base_color = (base_color or base_website_color() or "").lower()
    existing = env.ref(FORK_PALETTE_XMLID, raise_if_not_found=False)
    if base_color != FORK_WEBSITE_COLOR:
        if base_color != ODOO_WEBSITE_COLOR:
            _logger.warning("Unknown default website colour %s: the website palette stays Odoo's", base_color)
        return existing
    if existing:
        return existing
    asset = env["ir.asset"].sudo().create({
        "name": "Varyshop: website palette of the varyshop/website fork",
        "bundle": "web._assets_primary_variables",
        "directive": "after",
        "target": BRAND_VARIABLES_PATH,
        "path": FORK_PALETTE_PATH,
        "sequence": 100,
    })
    env["ir.model.data"].sudo()._update_xmlids([
        {"xml_id": FORK_PALETTE_XMLID, "record": asset, "noupdate": True},
    ])
    _logger.info("Website palette of the varyshop/website fork kept (%s)", FORK_PALETTE_PATH)
    return asset


def post_init_hook(env):
    """Name of the installable web app (PWA). Odoo's default is "Odoo"; a name someone set stays."""
    params = env["ir.config_parameter"].sudo()
    if params.get_param(APP_NAME_PARAM, "Odoo") == "Odoo":
        params.set_param(APP_NAME_PARAM, NAME)
    keep_website_palette(env)


def uninstall_hook(env):
    params = env["ir.config_parameter"].sudo()
    if params.get_param(APP_NAME_PARAM) == NAME:
        params.set_param(APP_NAME_PARAM, False)
