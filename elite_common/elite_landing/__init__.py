import logging

from . import controllers, models

_logger = logging.getLogger(__name__)

COMPANY_DOMAIN = "https://www.elite-company.cz"


def post_init_hook(env):
    """www.elite-company.cz goes to the Elite website only when no other website has it: website domains are
    unique, and today the Elite Trafika website may still answer on it (README, Nasazení)."""
    website = env.ref("elite_landing.website_company", raise_if_not_found=False)
    if not website or website.domain:
        return
    taken = env["website"].search([("domain", "=", COMPANY_DOMAIN), ("id", "!=", website.id)], limit=1)
    if taken:
        _logger.warning("Website %s already has domain %s; set it on website %s by hand once it is free.",
                        taken.name, COMPANY_DOMAIN, website.name)
        return
    website.domain = COMPANY_DOMAIN
