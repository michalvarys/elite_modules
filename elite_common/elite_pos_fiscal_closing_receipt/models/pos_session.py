from collections import defaultdict

from odoo import models


class PosSession(models.Model):
    _inherit = "pos.session"

    # ------------------------------------------------------------------ closing receipt: pairs together

    def _elite_payments_per_method(self):
        """A fiscal method and its non-fiscal alternative make one row, as in the closing popup."""
        rows = super()._elite_payments_per_method()
        by_name = {row["name"]: row for row in rows}
        for fiscal, alternative in self._elite_method_pairs():
            source = by_name.get(alternative.name)
            target = by_name.get(fiscal.name)
            if source is None or source is target:
                continue
            if target is None:
                source["name"] = fiscal.name
                by_name[fiscal.name] = source
                continue
            target["total"] = self.currency_id.round(target["total"] + source["total"])
            rows.remove(source)
        return rows

    def _elite_cash_details(self):
        """Cash in the drawer, fiscal and non-fiscal together, as in the closing popup."""
        cash = super()._elite_cash_details()
        other = self._elite_paired_cash() if cash else False
        if other:
            currency = self.currency_id
            amount, _count = self._elite_closed_payments(other)
            cash["payments"] = currency.round(cash["payments"] + amount)
            cash["expected"] = currency.round(cash["expected"] + amount)
            if "counted" in cash:
                # the counted cash of a closed session is stored without the non-fiscal cash
                cash["counted"] = currency.round(cash["counted"] + amount)
                cash["difference"] = currency.round(cash["counted"] - cash["expected"])
        return cash

    # ------------------------------------------------------------------ fiscal closing

    def get_elite_closing_receipt(self):
        """The back-office print of the fiscal closing goes through the closing receipt report,
        asked for by the ``elite_fiscal_closing`` key in the context."""
        if self.env.context.get("elite_fiscal_closing"):
            return self.with_context(elite_fiscal_closing=False).get_elite_fiscal_closing()
        return super().get_elite_closing_receipt()

    def action_print_elite_fiscal_closing(self):
        """Print the fiscal closing of these sessions through the browser's print dialog."""
        action = self.action_print_elite_closing_receipt()
        action["params"]["context"]["elite_fiscal_closing"] = True
        return action

    def get_elite_fiscal_closing(self):
        """The closing receipt of the session with fiscal payments only: an order paid partly by a
        non-fiscal method counts with the fiscal share of its payments, as in the monthly report."""
        self.ensure_one()
        self.check_access("read")
        session = self.sudo()
        data = session.get_elite_closing_receipt()
        currency = session.currency_id
        orders = session._get_closed_orders()
        paid = defaultdict(float)
        fiscal = defaultdict(float)
        methods = defaultdict(float)
        for payment in orders.payment_ids:
            paid[payment.pos_order_id.id] += payment.amount
            if payment.payment_method_id.fiscal_report:
                fiscal[payment.pos_order_id.id] += payment.amount
                methods[payment.payment_method_id] += payment.amount

        Config = self.env["pos.config"]
        rates = defaultdict(lambda: {"base": 0.0, "tax": 0.0})
        categories = {}
        fiscal_orders = orders.filtered(lambda o: not currency.is_zero(fiscal[o.id]))
        for order in fiscal_orders:
            share = fiscal[order.id] / paid[order.id] if not currency.is_zero(paid[order.id]) else 1.0
            for line in order.lines:
                for rate, base, tax in Config._elite_line_vat(line):
                    rates[rate]["base"] += base * share
                    rates[rate]["tax"] += tax * share
                name = line.product_id.pos_categ_ids[:1].name or "Bez kategorie"
                category = categories.setdefault(name, {"name": name, "qty": 0.0, "total": 0.0, "products": {}})
                category["qty"] += line.qty
                category["total"] += line.price_subtotal_incl * share
                product = category["products"].setdefault(
                    line.product_id.id, {"name": line.full_product_name or line.product_id.display_name,
                                         "qty": 0.0, "total": 0.0})
                product["qty"] += line.qty
                product["total"] += line.price_subtotal_incl * share

        vat = []
        for rate in sorted(rates):
            base, tax = currency.round(rates[rate]["base"]), currency.round(rates[rate]["tax"])
            if currency.is_zero(base) and currency.is_zero(tax):
                continue
            vat.append({"name": "%g %%" % rate, "base": base, "tax": tax, "total": currency.round(base + tax)})
        total = currency.round(sum(fiscal.values()))

        cash = data["cash"]
        if cash:
            fiscal_cash = sum(amount for method, amount in methods.items() if method.type == "cash")
            moves = sum(move["amount"] for move in cash["moves"])
            cash = {
                "name": cash["name"],
                "opening": cash["opening"],
                "payments": currency.round(fiscal_cash),
                "moves": cash["moves"],
                "expected": currency.round(cash["opening"] + fiscal_cash + moves),
            }
        data.update({
            "fiscal": True,
            "orders": len(fiscal_orders),
            "total": total,
            "payments": [{"name": method.name, "total": currency.round(amount)}
                         for method, amount in sorted(methods.items(), key=lambda m: (m[0].sequence, m[0].id))
                         if not currency.is_zero(amount)],
            "cash": cash,
            "vat": vat,
            "discounts": {"count": 0, "amount": 0.0},
            "refunds": {"qty": 0, "total": 0.0},
            "rounding": currency.round(total - sum(row["total"] for row in vat)),
            "categories": [{
                "name": category["name"],
                "qty": category["qty"],
                "total": currency.round(category["total"]),
                "products": [dict(product, total=currency.round(product["total"]))
                             for product in category["products"].values()],
            } for category in sorted(categories.values(), key=lambda c: c["name"])],
        })
        return data
