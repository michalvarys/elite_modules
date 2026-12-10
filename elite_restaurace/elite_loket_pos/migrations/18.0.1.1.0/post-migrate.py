"""Requests of the Loket staff (December 2026) applied to the till that already exists: the menu items are
noupdate data, so the module update alone would only add the new items and groups.

- items in the order of zbozi.csv, and the till ordered by it (product_order of elite_pos_product_order);
- "Rozlévané víno 0,2 l" is the white wine now (the red one is a new item);
- kebab and the meat platter in Rytířské talíře (unless the staff has put them elsewhere);
- the printers of the till printing the kitchen print the kitchen extras (Doplňky / Z kuchyně) too."""
import csv
import logging

from odoo import SUPERUSER_ID, api
from odoo.tools.misc import file_path

_logger = logging.getLogger(__name__)

MODULE = "elite_loket_pos"
OLD_WINE_NAME = "Rozlévané víno 0,2 l"


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {"active_test": False})

    def ref(name):
        return env.ref("%s.%s" % (MODULE, name), raise_if_not_found=False)

    with open(file_path("%s/zbozi.csv" % MODULE), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for sequence, row in enumerate(rows, start=1):
        template = ref("product_%s" % row["kod"])
        if template and template.sequence != sequence:
            template.sequence = sequence

    wine = ref("product_vino_rozlevane")
    new_name = next(row["nazev"] for row in rows if row["kod"] == "vino_rozlevane")
    if wine:
        for lang in env["res.lang"].search([("active", "=", True)]).mapped("code"):
            if wine.with_context(lang=lang).name == OLD_WINE_NAME:
                wine.with_context(lang=lang).name = new_name

    main_courses, knights = ref("pos_category_hlavni"), ref("pos_category_rytirske")
    for kod in ("lyulya_kebab", "masova_misa"):
        template = ref("product_%s" % kod)
        if template and template.pos_categ_ids == main_courses:
            template.pos_categ_ids = [(6, 0, knights.ids)]

    till = ref("pos_config")
    if not till:
        return
    till.product_order = "sequence"
    kitchen, extras = ref("pos_category_kuchyne"), ref("pos_category_doplnky_kuchyne")
    for printer in till.printer_ids:
        if kitchen in printer.product_categories_ids and extras not in printer.product_categories_ids:
            printer.product_categories_ids = [(4, extras.id)]
            _logger.info("Elite Loket: printer %s prints %s too", printer.name, extras.display_name)
