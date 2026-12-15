/** @odoo-module **/
/**
 * Overview of one unit: till sales, expenses and the difference (client action
 * "elite_finance.dashboard"). The action names the unit and the page title in params.
 * The arena has its own overview (elite_arena_ggleap), it only reuses the panels.
 */
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { loadBundle } from "@web/core/assets";
import { Component, onWillStart, useState } from "@odoo/owl";
import { ExpensePanels, FinanceChart, SalesPanels, useFinanceActions } from "./panels";
import {
    COLORS, delta, expenseBars, firstSaleNote, iso, money, moneyChartOptions, number, periodLabel, presets, stackValues, timeRows,
} from "./utils";

const MODES = [
    { key: "both", label: "Příjmy a výdaje" },
    { key: "sales", label: "Jen prodej" },
    { key: "expenses", label: "Jen výdaje" },
];

export class FinanceDashboard extends Component {
    static template = "elite_finance.Dashboard";
    static components = { ExpensePanels, FinanceChart, SalesPanels };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.params = this.props.action.params || {};
        this.modes = MODES;
        const today = new Date(); today.setHours(12, 0, 0, 0);
        this.presets = presets(today);
        this.presetList = Object.entries(this.presets).map(([key, p]) => ({ key, label: p.label }));
        this.state = useState({ preset: "month", from: "", to: "", loading: true, mode: "both", version: 0 });
        this.data = null;
        this.money = money; this.number = number; this.periodLabel = periodLabel;
        this.reload = () => this.load();
        this.actions = useFinanceActions(() => this.data.finance, () => this.data.period, this.reload);
        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
            await this.load();
        });
    }

    async load() {
        this.state.loading = true;
        const p = this.presets[this.state.preset];
        const day = (d) => (d ? iso(d) : null);
        const args = p
            ? [day(p.from), day(p.to), day(p.compareFrom), day(p.compareTo), this.state.preset !== "all"]
            : [this.state.from || null, this.state.to || null, null, null, true];
        const request = (this.request = this.orm.call("elite.finance.dashboard", "get_data", [this.params.unit, ...args]));
        const data = await request;
        if (request !== this.request) return;  // a newer period was chosen meanwhile
        this.data = data;
        Object.assign(this.state, { from: data.period.from, to: data.period.to, loading: false, version: this.state.version + 1 });
    }
    setPreset(key) { this.state.preset = key; return this.load(); }
    setMode(key) { this.state.mode = key; }
    onDateChange(field, ev) { this.state[field] = ev.target.value; this.state.preset = "custom"; return this.load(); }

    get showSales() { return this.state.mode !== "expenses"; }
    get showExpenses() { return this.state.mode !== "sales"; }

    /** One plain sentence about the period. */
    get headline() {
        const k = this.data.kpi, p = this.presets[this.state.preset];
        const word = p ? p.word : "v období " + periodLabel(this.data.period);
        const when = word.charAt(0).toUpperCase() + word.slice(1);
        if (!k.sales && !k.expenses) return when + " není žádný prodej ani výdaj.";
        if (this.state.mode === "expenses") {
            return k.expense_count ? when + " byly výdaje " + money(k.expenses) + "." : when + " není zapsaný žádný výdaj.";
        }
        let text = when + " se prodalo za " + money(k.sales);
        if (this.state.mode === "sales") return text + ".";
        if (!k.expense_count) return text + ". Výdaje zatím nejsou zapsané, proto nejde říct, kolik zbylo.";
        text += " a výdaje byly " + money(k.expenses) + ". ";
        return text + (k.result >= 0 ? "Zbývá " + money(k.result) + "." : "Výdaje jsou o " + money(-k.result) + " vyšší než prodej.");
    }
    get note() { return this.showSales ? firstSaleNote(this.data.finance, this.data.period) : ""; }
    get cards() {
        const k = this.data.kpi, prev = this.data.kpi_previous, a = this.actions, days = this.data.period.days;
        const card = (key, label, value, hint, open, costly) => ({ key, label, value, hint, open,
            delta: prev ? delta(k[key], prev[key], costly) : { text: "", cls: "" }, cls: key === "result" && k.result < 0 ? "text-danger" : "" });
        const sales = card("sales", "Prodej", money(k.sales), "bez DPH " + money(k.sales_untaxed), () => a.openReceipts());
        const expenses = card("expenses", "Výdaje", money(k.expenses), "bez DPH " + money(k.expenses_untaxed), () => a.openExpenses(), true);
        const result = card("result", "Zbývá (prodej − výdaje)", money(k.result), "obojí včetně DPH", () => a.openExpenses());
        const orders = card("sales_orders", "Účtenek", number(k.sales_orders), "za den " + number(k.sales_orders / days), () => a.openReceipts());
        const average = card("avg_order", "Průměrná účtenka", money(k.avg_order), "", () => a.openReceipts());
        const count = card("expense_count", "Počet výdajů", number(k.expense_count), "za den " + money(k.expenses / days), () => a.openExpenses(), true);
        return { both: [sales, expenses, result, orders, average], sales: [sales, orders, average], expenses: [expenses, count, result] }[this.state.mode];
    }
    get chartTitle() {
        return { both: "Prodej a výdaje v čase", sales: "Prodej v čase", expenses: "Výdaje v čase" }[this.state.mode];
    }
    /** Cached per data and mode, so a re-render does not redraw the chart. */
    get chart() {
        const key = this.state.version + this.state.mode;
        if (this.chartKey !== key) {
            this.chartKey = key;
            const { rows, labels } = timeRows(this.data.daily, ["sales", "expense"]);
            const sales = { label: "Prodej", data: rows.map((r) => r.sales), backgroundColor: COLORS.sales, stack: "income", order: 2 };
            const datasets = {
                sales: () => [sales],
                expenses: () => expenseBars(rows, this.data.finance.expense_categories),
                both: () => [sales,
                    { label: "Výdaje", data: rows.map((r) => r.expense), backgroundColor: COLORS.expense, stack: "expense", order: 2 },
                    { type: "line", label: "Zbývá", data: rows.map((r) => r.sales - r.expense), borderColor: COLORS.result,
                      backgroundColor: COLORS.result, borderWidth: 2, pointRadius: 2, tension: 0.25, stack: "result", order: 1 }],
            }[this.state.mode]();
            this.cachedChart = { type: "bar", plugins: [stackValues], data: { labels, datasets }, options: moneyChartOptions() };
        }
        return this.cachedChart;
    }
}

registry.category("actions").add("elite_finance.dashboard", FinanceDashboard);
