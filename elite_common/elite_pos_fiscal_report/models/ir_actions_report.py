import base64

import lxml.html
from markupsafe import Markup

from odoo import models
from odoo.tools.misc import file_open

from .pos_config import VARYSHOP_FOOTER

FISCAL_REPORT = "elite_pos_fiscal_report.report_fiscal"

# The sales report is Czech. Layout labels that Odoo leaves in English when the Czech
# translations are not loaded in the database.
CZECH_LABELS = [
    ("Company ID:", "IČO:"),
    ("Tax ID:", "DIČ:"),
    ("VAT:", "DIČ:"),
    ("Page <span", "Strana <span"),
    ("Czech Republic", "Česká republika"),
]


def czech_labels(html):
    for english, czech in CZECH_LABELS:
        html = html.replace(english, czech)
    return html


def varyshop_logo():
    """The Varyshop logo inline, so the PDF does not depend on wkhtmltopdf reaching the server."""
    with file_open("elite_pos_fiscal_report/static/img/varyshop_logo.png", "rb") as logo:
        return "data:image/png;base64,%s" % base64.b64encode(logo.read()).decode()


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def _prepare_html(self, html, report_model=False):
        """The sales report keeps the company's document layout and adds the Varyshop logo and
        the Varyshop POS line under the company footer of every page."""
        bodies, res_ids, header, footer, paperformat_args = super()._prepare_html(html, report_model=report_model)
        if self.report_name == FISCAL_REPORT and header:
            header = Markup(czech_labels(str(header)))
        if self.report_name == FISCAL_REPORT and footer:
            root = lxml.html.document_fromstring(czech_labels(str(footer)))
            logo = varyshop_logo()
            for company_footer in root.xpath("//div[@id='minimal_layout_report_footers']/*"):
                line = lxml.html.fragment_fromstring(
                    '<div class="o_elite_varyshop_footer" style="text-align: center; font-size: 10px; '
                    'color: #3D7BD9; margin-top: 4px;">'
                    '<img alt="Varyshop" style="height: 11px; vertical-align: middle; margin-right: 6px;"/>'
                    '<span style="vertical-align: middle;"></span></div>')
                line[0].set("src", logo)
                line[1].text = VARYSHOP_FOOTER
                company_footer.append(line)
            footer = Markup(lxml.html.tostring(root, doctype="<!DOCTYPE html>", encoding="unicode"))
        return bodies, res_ids, header, footer, paperformat_args
