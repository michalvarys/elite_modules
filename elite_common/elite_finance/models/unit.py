"""A unit is one business (arena, tobacco shop) whose income and expenses are watched together.

The module of the business creates its unit in data and ties it to the company, so the dashboards
know which tills to read and expenses of one business never mix with another."""

from odoo import api, fields, models


class FinanceUnit(models.Model):
    _name = "elite.finance.unit"
    _description = "Provoz (příjmy a výdaje)"
    _order = "name"

    name = fields.Char(string="Název", required=True)
    company_id = fields.Many2one("res.company", string="Firma", ondelete="restrict",
                                 help="Firma, pod kterou běží pokladna provozu.")
    pos_config_ids = fields.Many2many("pos.config", string="Pokladny",
                                      help="Z kterých pokladen se berou příjmy. Prázdné = všechny pokladny firmy.")
    reader_group_id = fields.Many2one("res.groups", string="Kdo vidí výdaje", readonly=True,
                                      help="Skupina uživatelů, která vidí a zapisuje výdaje provozu.")

    @api.model
    def _link_company(self, xmlid, company_name):
        """Called from the data of a business module: ties the unit to the company once it exists.
        A company chosen by the user is kept."""
        unit = self.env.ref(xmlid).sudo()
        if not unit.company_id:
            unit.company_id = self.env["res.company"].sudo().search([("name", "=", company_name)], limit=1)

    def _till_ids(self):
        """Tills of the unit; a unit without a company has none (never all tills of the database)."""
        self.ensure_one()
        unit = self.sudo()
        if unit.pos_config_ids:
            return unit.pos_config_ids.ids
        if not unit.company_id:
            return []
        return self.env["pos.config"].sudo().with_context(active_test=False).search(
            [("company_id", "=", unit.company_id.id)]).ids

    def _user_sees_expenses(self):
        self.ensure_one()
        return self.env.su or self.sudo().reader_group_id in self.env.user.groups_id
