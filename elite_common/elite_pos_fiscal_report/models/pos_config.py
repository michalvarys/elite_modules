import calendar
from collections import defaultdict
from datetime import date, datetime, time

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError

VARYSHOP_FOOTER = "Prodejní systém Varyshop POS - varyshop.cz/pos - info@varyshop.cz - Varyshop LLC - B20250061914"

MONTHS = ["leden", "únor", "březen", "duben", "květen", "červen", "červenec", "srpen", "září", "říjen",
          "listopad", "prosinec"]


class PosConfig(models.Model):
    _inherit = "pos.config"

    @api.model_create_multi
    def create(self, vals_list):
        configs = super().create(vals_list)
        configs._elite_add_nonfiscal_methods()
        return configs

    def write(self, vals):
        result = super().write(vals)
        if "payment_method_ids" in vals:
            self._elite_add_nonfiscal_methods()
        return result

    def _elite_add_nonfiscal_methods(self):
        """The till must offer the non-fiscal alternative of each of its payment methods."""
        for config in self:
            missing = config.payment_method_ids.nonfiscal_method_id - config.payment_method_ids
            if missing:
                config.write({"payment_method_ids": [(4, method.id) for method in missing]})

    def _elite_tz(self):
        return pytz.timezone(self.env.user.tz or "Europe/Prague")

    def _elite_month_bounds(self, year, month):
        """UTC datetimes of the start of the month and of the next month in the user's time zone."""
        tz = self._elite_tz()
        first = date(year, month, 1)
        last_day = calendar.monthrange(year, month)[1]
        next_first = date(year + (month == 12), month % 12 + 1, 1)
        to_utc = lambda day: tz.localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        return to_utc(first), to_utc(next_first), first, date(year, month, last_day)

    def get_elite_fiscal_report(self, year, month, daily=False):
        """Monthly sales report of the till's company, printed from the till (see _elite_fiscal_report)."""
        self.ensure_one()
        self.check_access("read")
        config = self.sudo()
        data = self.env["pos.config"].sudo()._elite_fiscal_report(config.company_id, year, month, daily=daily)
        data["config"] = config.name
        return data

    @api.model
    def _elite_address(self, company):
        """Address lines of a company: street, street 2, zip and city."""
        return [line for line in (
            company.street, company.street2,
            " ".join(part for part in (company.zip, company.city) if part),
        ) if line]

    @api.model
    def _elite_legal_company(self, company):
        """Company whose details head the report: the company itself, or for a branch without its own
        company ID (IČO) the nearest parent company that has one."""
        for candidate in company.parent_ids[::-1]:
            if candidate.company_registry:
                return candidate
        return company

    @api.model
    def _elite_fiscal_report(self, company, year, month, daily=False):
        """Fiscal payments of a company in a calendar month with the VAT breakdown.

        The fiscal part of each order comes from pos.order._elite_fiscal_payments (with EET: exactly
        the sale registered in EET). An order paid partly by a non-fiscal method
        counts with the fiscal share of its payments, so the VAT of its lines is prorated by that
        share. Refunds are negative orders and lower the month they were made in. The difference
        between the fiscal payments and the VAT breakdown (cash rounding) is reported separately.
        With daily, "days" lists the days of the month with sales, each with its own breakdown in
        the rates of the month and split by fiscal payment method; an order paid by several methods
        counts in each with that method's share of its payments. Callers check access; this reads as the given
        environment (sudo for the till)."""
        year, month = int(year), int(month)
        if not 1 <= month <= 12:
            raise UserError(_("Neplatný měsíc."))
        currency = company.currency_id
        tz = self._elite_tz()
        start, end, first_day, last_day = self._elite_month_bounds(year, month)

        orders = self.env["pos.order"].sudo().search([
            ("company_id", "=", company.id),
            ("state", "in", ("paid", "done", "invoiced")),
            ("date_order", ">=", start),
            ("date_order", "<", end),
        ])
        paid = defaultdict(float)
        fiscal = defaultdict(float)
        methods = defaultdict(float)
        order_methods = defaultdict(lambda: defaultdict(float))
        tills = defaultdict(float)
        for payment in orders.payment_ids:
            paid[payment.pos_order_id.id] += payment.amount
        for order in orders:
            for method, amount in order._elite_fiscal_payments().items():
                fiscal[order.id] += amount
                methods[method.name] += amount
                order_methods[order.id][method.name] += amount
                tills[order.config_id.name] += amount

        rates = defaultdict(lambda: {"base": 0.0, "tax": 0.0})
        day_rates = defaultdict(lambda: defaultdict(lambda: {"base": 0.0, "tax": 0.0}))
        day_totals = defaultdict(float)
        day_orders = defaultdict(int)
        rate_amounts = lambda: defaultdict(lambda: {"base": 0.0, "tax": 0.0})
        day_method_rates = defaultdict(lambda: defaultdict(rate_amounts))
        day_method_totals = defaultdict(lambda: defaultdict(float))
        fiscal_orders = orders.filtered(lambda o: not currency.is_zero(fiscal[o.id]))
        for order in fiscal_orders:
            day = pytz.utc.localize(order.date_order).astimezone(tz).date()
            day_totals[day] += fiscal[order.id]
            day_orders[day] += 1
            no_paid = currency.is_zero(paid[order.id])
            share = fiscal[order.id] / paid[order.id] if not no_paid else 1.0
            method_shares = {
                name: (amount / paid[order.id] if not no_paid else amount / fiscal[order.id])
                for name, amount in order_methods[order.id].items()
            }
            for name, amount in order_methods[order.id].items():
                day_method_totals[day][name] += amount
            for line in order.lines:
                for rate, base, tax in self._elite_line_vat(line):
                    for target in (rates[rate], day_rates[day][rate]):
                        target["base"] += base * share
                        target["tax"] += tax * share
                    for name, method_share in method_shares.items():
                        target = day_method_rates[day][name][rate]
                        target["base"] += base * method_share
                        target["tax"] += tax * method_share

        def breakdown(amounts, keep):
            result = []
            for rate in keep:
                base = currency.round(amounts[rate]["base"]) if rate in amounts else 0.0
                tax = currency.round(amounts[rate]["tax"]) if rate in amounts else 0.0
                result.append({"rate": rate, "base": base, "tax": tax, "total": currency.round(base + tax)})
            return result

        month_rates = [rate for rate in sorted(rates) if not (
            currency.is_zero(rates[rate]["base"]) and currency.is_zero(rates[rate]["tax"]))]
        vat = breakdown(rates, month_rates)
        total = currency.round(sum(fiscal.values()))
        base = currency.round(sum(row["base"] for row in vat))
        tax = currency.round(sum(row["tax"] for row in vat))
        rows = lambda totals: [{"name": name, "total": currency.round(amount)}
                               for name, amount in sorted(totals.items()) if not currency.is_zero(amount)]
        days = []
        if daily:
            for day in sorted(day for day in day_orders if first_day <= day <= last_day):
                day_vat = breakdown(day_rates.get(day, {}), month_rates)
                day_total = currency.round(day_totals.get(day, 0.0))
                day_base = currency.round(sum(row["base"] for row in day_vat))
                day_tax = currency.round(sum(row["tax"] for row in day_vat))
                day_payments = []
                for name in sorted(day_method_totals[day]):
                    amounts = day_method_rates[day][name]
                    keep = [rate for rate in month_rates if rate in amounts and not (
                        currency.is_zero(amounts[rate]["base"]) and currency.is_zero(amounts[rate]["tax"]))]
                    method_vat = breakdown(amounts, keep)
                    method_total = currency.round(day_method_totals[day][name])
                    if not method_vat and currency.is_zero(method_total):
                        continue
                    method_base = currency.round(sum(row["base"] for row in method_vat))
                    method_tax = currency.round(sum(row["tax"] for row in method_vat))
                    day_payments.append({
                        "name": name,
                        "vat": method_vat,
                        "base": method_base,
                        "tax": method_tax,
                        "rounding": currency.round(method_total - method_base - method_tax),
                        "total": method_total,
                    })
                days.append({
                    "date": fields.Date.to_string(day),
                    "label": "%s. %s." % (day.day, day.month),
                    "orders": day_orders[day],
                    "vat": day_vat,
                    "payments": day_payments,
                    "base": day_base,
                    "tax": day_tax,
                    "rounding": currency.round(day_total - day_base - day_tax),
                    "total": day_total,
                })
        legal = self._elite_legal_company(company)
        return {
            "company": legal.name,
            "branch": ", ".join([company.name] + self._elite_address(company)) if legal != company else "",
            "address": self._elite_address(legal),
            "company_registry": legal.company_registry or "",
            "vat_number": legal.vat or "",
            "year": year,
            "month": month,
            "month_name": "%s %s" % (MONTHS[month - 1], year),
            "date_from": fields.Date.to_string(first_day),
            "date_to": fields.Date.to_string(last_day),
            "orders": len(fiscal_orders),
            "vat": vat,
            "base": base,
            "tax": tax,
            "rounding": currency.round(total - base - tax),
            "total": total,
            "payments": rows(methods),
            "tills": rows(tills),
            "daily": bool(daily),
            "days": days,
            "footer": VARYSHOP_FOOTER,
        }

    @api.model
    def _elite_line_vat(self, line):
        """(rate, base, tax) of an order line, one item per VAT rate; untaxed lines are rate 0."""
        taxes = line.tax_ids_after_fiscal_position
        if len(taxes) <= 1 and taxes.amount_type in (False, "percent"):
            return [(taxes.amount or 0.0, line.price_subtotal, line.price_subtotal_incl - line.price_subtotal)]
        order = line.order_id
        computed = taxes.compute_all(
            line.price_unit * (1 - (line.discount or 0.0) / 100.0), order.currency_id, line.qty,
            product=line.product_id, partner=order.partner_id,
        )
        result = [(0.0, computed["total_excluded"], 0.0)] if not computed["taxes"] else []
        for item in computed["taxes"]:
            tax = self.env["account.tax"].browse(item["id"])
            result.append((tax.amount if tax.amount_type == "percent" else 0.0, item["base"], item["amount"]))
        return result
