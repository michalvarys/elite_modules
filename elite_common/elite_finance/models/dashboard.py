"""Figures for the client action ``elite_finance.dashboard``: till sales, expenses and the
difference of one unit. The unit comes from the action (params.unit = xmlid)."""

from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError


class FinanceDashboard(models.AbstractModel):
    _name = "elite.finance.dashboard"
    _description = "Přehled příjmů a výdajů"

    @api.model
    def _unit(self, xmlid):
        unit = self.env.ref(xmlid, raise_if_not_found=False)
        if not unit or unit._name != "elite.finance.unit" or not unit._user_sees_expenses():
            raise AccessError("Tento přehled vidí jen uživatelé s přístupem k příjmům a výdajům provozu.")
        return unit.sudo()

    @api.model
    def get_data(self, unit, date_from=None, date_to=None, compare_from=None, compare_to=None, compare=True):
        unit = self._unit(unit)
        report = self.env["elite.finance.report"]
        bounds, today = report._bounds(unit, True), report._today()
        d_from = fields.Date.to_date(date_from) or bounds["first"] or today
        d_to = fields.Date.to_date(date_to) or bounds["last"] or today
        if d_to < d_from:
            d_from, d_to = d_to, d_from
        if compare_from and compare_to:
            p_from, p_to = fields.Date.to_date(compare_from), fields.Date.to_date(compare_to)
        else:
            p_to = d_from - timedelta(days=1)
            p_from = p_to - (d_to - d_from)
        start, end = report._utc_bounds(d_from, d_to)
        return {
            "period": {"from": fields.Date.to_string(d_from), "to": fields.Date.to_string(d_to),
                       "days": (d_to - d_from).days + 1,
                       "utc_from": fields.Datetime.to_string(start), "utc_to": fields.Datetime.to_string(end)},
            "previous": {"from": fields.Date.to_string(p_from), "to": fields.Date.to_string(p_to)},
            "kpi": self._kpi(unit, d_from, d_to),
            "kpi_previous": self._kpi(unit, p_from, p_to) if compare else False,
            "daily": self._daily(unit, d_from, d_to),
            "finance": report._panels(unit, d_from, d_to, True),
        }

    def _kpi(self, unit, d_from, d_to):
        report = self.env["elite.finance.report"]
        out = dict(report._sales_kpi(unit, d_from, d_to), **report._expense_kpi(unit, d_from, d_to))
        out["result"] = out["sales"] - out["expenses"]
        return out

    def _daily(self, unit, d_from, d_to):
        """One row per day, also for the days without a sale."""
        report = self.env["elite.finance.report"]
        sales, expenses = report._sales_daily(unit, d_from, d_to), report._expense_daily(unit, d_from, d_to)
        rows = []
        for i in range((d_to - d_from).days + 1):
            day = d_from + timedelta(days=i)
            by_category = expenses.get(day, {})
            rows.append({"date": fields.Date.to_string(day), "sales": sales.get(day, 0.0),
                         "expense": sum(by_category.values()), "by_category": by_category})
        return rows
