from odoo import _, api, models
from odoo.exceptions import AccessError
from odoo.tools import html2plaintext


class ReportFiscal(models.AbstractModel):
    _name = "report.elite_pos_fiscal_report.report_fiscal"
    _description = "Měsíční report prodejů pro účetní"

    @api.model
    def _get_report_values(self, docids, data=None):
        wizards = self.env["elite.pos.fiscal.report.wizard"].browse(docids)
        reports = []
        for wizard in wizards:
            if wizard.company_id not in self.env.user.company_ids:
                raise AccessError(_("K firmě %s nemáte přístup.", wizard.company_id.name))
            report = self.env["pos.config"].sudo()._elite_fiscal_report(
                wizard.company_id, wizard.year, wizard.month, daily=wizard.daily)
            report["currency"] = wizard.company_id.currency_id
            report["legal_company"] = self.env["pos.config"]._elite_legal_company(wizard.company_id).sudo()
            report["day_rounding"] = any(day["rounding"] for day in report["days"])
            reports.append(report)
        # the company header of the layout must fit above the report: the paper format of the
        # company unless its logo and details need more room (see _elite_header_mm)
        header = max([self._elite_header_mm(report["legal_company"]) or 0 for report in reports] or [0])
        return {
            "data_report_margin_top": header or None,
            "data_report_header_spacing": header or None,
            "report_lang": "cs_CZ" if self.env["res.lang"]._lang_get("cs_CZ") else self.env.lang,
            "doc_ids": docids,
            "doc_model": "elite.pos.fiscal.report.wizard",
            "docs": wizards,
            "reports": reports,
        }

    @api.model
    def _elite_header_mm(self, company):
        """Top margin (mm) the company header of the document layout needs, when the margin of the
        company's paper format is too small for its logo and company details; else None."""
        paperformat = company.paperformat_id or self.env.ref("base.paperformat_euro")
        if company.company_details and not company.is_company_details_empty:
            lines = len([line for line in html2plaintext(company.company_details).splitlines() if line.strip()])
        else:
            partner = company.partner_id
            lines = 1 + len([part for part in (
                partner.street, partner.street2, partner.zip or partner.city, partner.state_id, partner.country_id,
                partner.company_registry,
            ) if part])
        lines += 1 if company.vat else 0
        needed = 12 + (17 if company.logo else 0) + 6 * lines
        return needed if needed > paperformat.margin_top else None
