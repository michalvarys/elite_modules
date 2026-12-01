from . import controllers, models


def post_init_hook(env):
    """The page was agreed for elite-company.cz/imi-jack: bind it to that website when the database has it."""
    website = env["website"].search([("domain", "ilike", "elite-company.cz")], limit=1)
    page = env["elite.imi.jack.page"].get_page()
    if website and page and not page.website_id:
        page.website_id = website
