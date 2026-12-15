"""Income from the tills and expenses of one unit, shared by all dashboards.

Amounts are what customers paid and what the unit paid, both including VAT, so income minus
expenses compares like with like. The callers check access; tills are read by SQL, so a user
without the Point of Sale rights still sees the totals.

Dates are local days of the given time zone, orders are stored in UTC."""

from datetime import datetime, time, timedelta

import pytz

from odoo import fields, models

TOP_LIMIT = 10
SOLD_STATES = ("paid", "done", "invoiced")

# One row per sold line. Parameters: tz, tills, states, start, end.
LINES = """
    with lines as (
        select l.id, o.id as order_id, pp.product_tmpl_id as template_id, l.qty, l.price_subtotal_incl as amount,
               l.price_subtotal as untaxed, (o.date_order at time zone 'UTC' at time zone %s) as local
          from pos_order_line l
          join pos_order o on o.id = l.order_id
          join product_product pp on pp.id = l.product_id
         where o.config_id = any(%s) and o.state in %s and o.date_order >= %s and o.date_order < %s)
"""


class FinanceReport(models.AbstractModel):
    _name = "elite.finance.report"
    _description = "Příjmy z pokladny a výdaje provozu"

    # ------------------------------------------------------------------ dates
    def _tz(self):
        return pytz.timezone(self.env.user.tz or self.env.context.get("tz") or "Europe/Prague")

    def _utc_bounds(self, d_from, d_to):
        tz = self._tz()
        to_utc = lambda day: tz.localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        return to_utc(d_from), to_utc(d_to + timedelta(days=1))

    def _today(self):
        return datetime.now(pytz.utc).astimezone(self._tz()).date()

    def _bounds(self, unit, with_expenses):
        """First and last day with a sale or an expense; planned expenses (future rent) end today."""
        self.env.cr.execute("""
            select min((date_order at time zone 'UTC' at time zone %s)::date),
                   max((date_order at time zone 'UTC' at time zone %s)::date)
              from pos_order where config_id = any(%s) and state in %s""",
                            (self._tz().zone, self._tz().zone, unit._till_ids(), SOLD_STATES))
        days = [d for d in self.env.cr.fetchone() if d]
        if with_expenses:
            [(first, last)] = self._expenses()._read_group(
                [("unit_id", "=", unit.id), ("date", "<=", self._today())], [], ["date:min", "date:max"])
            days += [d for d in (first, last) if d]
        return {"first": min(days), "last": max(days)} if days else {"first": None, "last": None}

    # ------------------------------------------------------------------ tills
    def _first_sale(self, unit):
        """First local day with a sale: earlier income is not in Odoo, the overview says so."""
        self.env.cr.execute("""select min((date_order at time zone 'UTC' at time zone %s)::date) from pos_order
                                where config_id = any(%s) and state in %s""",
                            (self._tz().zone, unit._till_ids(), SOLD_STATES))
        return fields.Date.to_string(self.env.cr.fetchone()[0]) or False

    def _lines_params(self, unit, d_from, d_to):
        self.env["pos.order"].flush_model()
        self.env["pos.order.line"].flush_model()
        return (self._tz().zone, unit._till_ids(), SOLD_STATES, *self._utc_bounds(d_from, d_to))

    def _sales_kpi(self, unit, d_from, d_to):
        self.env.cr.execute(LINES + """
            select coalesce(sum(amount), 0), coalesce(sum(untaxed), 0),
                   count(distinct order_id) filter (where amount > 0)
              from lines""", self._lines_params(unit, d_from, d_to))
        sales, untaxed, orders = self.env.cr.fetchone()
        return {"sales": float(sales), "sales_untaxed": float(untaxed), "sales_orders": orders,
                "avg_order": float(sales) / orders if orders else 0.0}

    def _sales_daily(self, unit, d_from, d_to):
        """{local day: amount}"""
        self.env.cr.execute(LINES + "select local::date, sum(amount) from lines group by 1",
                            self._lines_params(unit, d_from, d_to))
        return {day: float(amount) for day, amount in self.env.cr.fetchall()}

    def _sales_products(self, unit, d_from, d_to):
        self.env.cr.execute(LINES + """
            select template_id, sum(qty), sum(amount) from lines
             group by 1 order by 3 desc, 1 limit %s""", (*self._lines_params(unit, d_from, d_to), TOP_LIMIT))
        rows = self.env.cr.fetchall()
        names = {t.id: t.name for t in self.env["product.template"].sudo().with_context(active_test=False).browse(
            [r[0] for r in rows])}
        return [{"id": tid, "name": names.get(tid) or "—", "quantity": float(qty), "amount": float(amount)}
                for tid, qty, amount in rows]

    def _sales_categories(self, unit, d_from, d_to):
        """Sales by the main group of the till; goods in more groups count in the first one."""
        self.env.cr.execute(LINES + """
            select (select min(r.pos_category_id) from pos_category_product_template_rel r
                     where r.product_template_id = template_id), sum(amount)
              from lines group by 1""", self._lines_params(unit, d_from, d_to))
        totals = {}
        for category_id, amount in self.env.cr.fetchall():
            category = self.env["pos.category"].sudo().browse(category_id or [])
            while category.parent_id:
                category = category.parent_id
            totals[category] = totals.get(category, 0.0) + float(amount)
        return sorted(({"id": c.id or 0, "label": c.name or "Bez skupiny", "amount": amount}
                       for c, amount in totals.items() if amount), key=lambda r: -r["amount"])

    def _sales_payments(self, unit, d_from, d_to):
        self.env["pos.payment"].flush_model()
        self.env.cr.execute("""
            select p.payment_method_id, sum(p.amount) from pos_payment p join pos_order o on o.id = p.pos_order_id
             where o.config_id = any(%s) and o.state in %s and o.date_order >= %s and o.date_order < %s
             group by 1""", self._lines_params(unit, d_from, d_to)[1:])
        methods = {}
        for method_id, amount in self.env.cr.fetchall():
            name = self.env["pos.payment.method"].sudo().browse(method_id).name
            methods[name] = methods.get(name, 0.0) + float(amount)
        return sorted(({"label": name, "amount": amount} for name, amount in methods.items() if abs(amount) >= 0.5),
                      key=lambda r: -r["amount"])

    # ------------------------------------------------------------------ expenses
    def _expenses(self):
        return self.env["elite.finance.expense"].sudo()

    def _expense_domain(self, unit, d_from, d_to):
        return [("unit_id", "=", unit.id), ("date", ">=", d_from), ("date", "<=", d_to)]

    def _expense_kpi(self, unit, d_from, d_to):
        [(amount, untaxed, count)] = self._expenses()._read_group(
            self._expense_domain(unit, d_from, d_to), [], ["amount:sum", "amount_untaxed:sum", "__count"])
        return {"expenses": amount or 0.0, "expenses_untaxed": untaxed or 0.0, "expense_count": count}

    def _expense_daily(self, unit, d_from, d_to):
        """{local day: {category id as text: amount}}"""
        out = {}
        for day, category, amount in self._expenses()._read_group(
                self._expense_domain(unit, d_from, d_to), ["date:day", "category_id"], ["amount:sum"]):
            out.setdefault(day, {})[str(category.id)] = amount or 0.0
        return out

    def _expense_categories(self, unit, d_from, d_to):
        rows = [{"id": category.id, "label": category.name, "color": category.color or "#64748b",
                 "amount": amount or 0.0, "count": count}
                for category, amount, count in self._expenses()._read_group(
                    self._expense_domain(unit, d_from, d_to), ["category_id"], ["amount:sum", "__count"])]
        return sorted(rows, key=lambda r: -r["amount"])

    def _top_expenses(self, unit, d_from, d_to):
        return [{"id": e.id, "name": e.name, "amount": e.amount, "date": fields.Date.to_string(e.date),
                 "category": e.category_id.name, "color": e.category_id.color or "#64748b"}
                for e in self._expenses().search(self._expense_domain(unit, d_from, d_to),
                                                 order="amount desc, date desc", limit=TOP_LIMIT)]

    # ------------------------------------------------------------------ for the dashboards
    def _panels(self, unit, d_from, d_to, with_expenses):
        """Data of the shared panels (static/src/dashboard/panels.js)."""
        unit = unit.sudo()
        user = self.env.user
        return {
            "unit_id": unit.id,
            "unit_name": unit.name,
            "company_id": unit.company_id.id,
            "company_name": unit.company_id.name,
            "till_ids": unit._till_ids(),
            "first_sale": self._first_sale(unit),
            # the records behind the numbers need the rights of the till and access to its company
            "can_open_sales": user.has_group("point_of_sale.group_pos_user") and unit.company_id in user.company_ids,
            "can_see_expenses": with_expenses,
            "sales_products": self._sales_products(unit, d_from, d_to),
            "sales_categories": self._sales_categories(unit, d_from, d_to),
            "sales_payments": self._sales_payments(unit, d_from, d_to),
            "expense_categories": self._expense_categories(unit, d_from, d_to) if with_expenses else [],
            "top_expenses": self._top_expenses(unit, d_from, d_to) if with_expenses else [],
        }
