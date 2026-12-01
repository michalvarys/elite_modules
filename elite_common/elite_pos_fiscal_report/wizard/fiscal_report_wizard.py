from dateutil.relativedelta import relativedelta

from odoo import api, fields, models

from odoo.addons.elite_pos_fiscal_report.models.pos_config import MONTHS


class EliteFiscalReportWizard(models.TransientModel):
    _name = "elite.pos.fiscal.report.wizard"
    _description = "Měsíční report fiskálních plateb pro účetní"

    def _default_period(self):
        return fields.Date.context_today(self) - relativedelta(months=1)

    company_id = fields.Many2one(
        "res.company", "Firma", required=True, default=lambda self: self.env.company,
        domain=lambda self: [("id", "in", self.env.companies.ids)],
    )
    month = fields.Selection(
        [(str(number), name) for number, name in enumerate(MONTHS, start=1)], "Měsíc", required=True,
        default=lambda self: str(self._default_period().month),
    )
    year = fields.Selection("_selection_year", "Rok", required=True,
                            default=lambda self: str(self._default_period().year))

    daily = fields.Boolean("Kompletní report (po dnech)",
                           help="Pod souhrn měsíce přidá tabulku dnů s prodejem a rozpisem DPH po dnech.")

    @api.model
    def _selection_year(self):
        this_year = fields.Date.context_today(self).year
        return [(str(year), str(year)) for year in range(this_year, this_year - 6, -1)]

    def action_print(self):
        self.ensure_one()
        return self.env.ref("elite_pos_fiscal_report.action_report_fiscal").report_action(self, config=False)
