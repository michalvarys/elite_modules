"""Fill in translations of new texts in views that already have translations.

`-u module` loads a PO file without overwriting, and a view whose arch already has a
translation for the language is then skipped as a whole: a text added to an existing view
(a button, a hint, the booking page) stays in English. `--i18n-overwrite` would fix it but
also rewrites every translation edited by hand (website editor, Odoo UI).

`fill_missing_term_translations` takes the module's PO files and, for each view text that is
still untranslated (empty or the same as the source), writes the PO translation - on the view
and on the website's copies of a QWeb page (same key). Texts translated already are kept."""
import logging
import os
from collections import defaultdict

from odoo.modules import get_module_path
from odoo.tools.translate import PoFileReader

_logger = logging.getLogger(__name__)


def _po_terms(path):
    """{(xmlid, model, field): {source: translation}} of the model_terms entries of a PO file."""
    out = defaultdict(dict)
    with open(path, "rb") as po:
        for entry in PoFileReader(po):
            if entry["type"] != "model_terms" or not entry["value"]:
                continue
            model, field = entry["name"].split(",")
            out[("%s.%s" % (entry["module"], entry["imd_name"]), model, field)][entry["src"]] = entry["value"]
    return out


def fill_missing_term_translations(env, module):
    path = get_module_path(module)
    langs = env["res.lang"].search([("active", "=", True), ("code", "!=", "en_US")]).mapped("code")
    filled = 0
    for lang in langs:
        po_path = os.path.join(path, "i18n", "%s.po" % lang)
        if not os.path.isfile(po_path):
            continue
        for (xmlid, model, field), terms in _po_terms(po_path).items():
            record = env.ref(xmlid, raise_if_not_found=False)
            if not record or record._name != model:
                continue
            records = record
            if model == "ir.ui.view" and record.key:
                records |= env["ir.ui.view"].with_context(active_test=False).search([("key", "=", record.key)])
            for rec in records:
                current = rec.get_field_translations(field, langs=[lang])[0]
                missing = {t["source"]: terms[t["source"]] for t in current
                           if t["source"] in terms and (not t["value"] or t["value"] == t["source"])}
                if missing:
                    rec.update_field_translations(field, {lang: missing})
                    filled += len(missing)
    _logger.info("%s: filled %s missing view translations", module, filled)
    return filled
