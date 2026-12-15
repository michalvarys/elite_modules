/** @odoo-module **/
/** Chart and panels shared by the overviews: goods sold at the till and expenses. Their data is
 *  elite.finance.report._panels() (prop `finance`); `period` is the period of the overview. */
import { useService } from "@web/core/utils/hooks";
import { Component, onMounted, onPatched, onWillUnmount, useRef } from "@odoo/owl";
import { PALETTE, doughnutConfig, money, number, periodLabel, sharePct } from "./utils";

/** Draws a Chart.js config; a new config object redraws it. The page loads web.chartjs_lib. */
export class FinanceChart extends Component {
    static template = "elite_finance.Chart";
    static props = { config: Object, height: { type: Number, optional: true } };

    setup() {
        this.canvas = useRef("canvas");
        const draw = () => {
            if (this.drawn === this.props.config) return;
            this.chart?.destroy();
            this.drawn = this.props.config;
            this.chart = new window.Chart(this.canvas.el, this.props.config);
        };
        onMounted(draw);
        onPatched(draw);
        onWillUnmount(() => this.chart?.destroy());
    }
}

/** Opening the records behind the numbers. `finance` and `period` are read at click time. */
export function useFinanceActions(getFinance, getPeriod, reload) {
    const action = useService("action");
    const company = useService("company");
    const notification = useService("notification");
    const title = (text) => text + " · " + periodLabel(getPeriod());
    const expenseContext = () => ({ default_unit_id: getFinance().unit_id });
    const expenseViews = [[false, "list"], [false, "pivot"], [false, "graph"], [false, "form"]];
    return {
        newExpense: () => action.doAction({
            type: "ir.actions.act_window", name: "Nový výdaj", res_model: "elite.finance.expense",
            views: [[false, "form"]], target: "new", context: expenseContext(),
        }, { onClose: reload }),
        openExpense: (row) => action.doAction({
            type: "ir.actions.act_window", name: "Výdaj", res_model: "elite.finance.expense", res_id: row.id,
            views: [[false, "form"]], target: "new", context: expenseContext(),
        }, { onClose: reload }),
        openExpenses: (extra = [], text = "Výdaje") => action.doAction({
            type: "ir.actions.act_window", name: title(text), res_model: "elite.finance.expense", views: expenseViews,
            domain: [["unit_id", "=", getFinance().unit_id], ["date", ">=", getPeriod().from], ["date", "<=", getPeriod().to], ...extra],
            context: expenseContext(),
        }),
        /** Receipts of the unit's tills. Odoo lists only receipts of the companies switched on in the top
         *  bar, so offer to switch the company on instead of showing an empty list. */
        openReceipts: (extra = [], text = "Účtenky") => {
            const f = getFinance();
            if (!f.can_open_sales) return;
            if (!company.activeCompanyIds.includes(f.company_id)) {
                notification.add("Účtenky patří firmě " + f.company_name + ", kterou teď nemáte zapnutou.", {
                    type: "warning",
                    buttons: [{ name: "Zapnout firmu " + f.company_name, primary: true,
                                onClick: () => company.setCompanies([...company.activeCompanyIds, f.company_id], false) }],
                });
                return;
            }
            return action.doAction({
                type: "ir.actions.act_window", name: title(text), res_model: "pos.order",
                views: [[false, "list"], [false, "pivot"], [false, "form"]],
                domain: [["config_id", "in", f.till_ids], ["state", "in", ["paid", "done", "invoiced"]],
                         ["date_order", ">=", getPeriod().utc_from], ["date_order", "<", getPeriod().utc_to], ...extra],
            });
        },
    };
}

export class SalesPanels extends Component {
    static template = "elite_finance.SalesPanels";
    static components = { FinanceChart };
    static props = { finance: Object, period: Object, reload: Function };

    setup() {
        this.actions = useFinanceActions(() => this.props.finance, () => this.props.period, () => this.props.reload());
        this.money = money; this.number = number; this.sharePct = sharePct;
    }
    /** Configs are cached per data set, so a re-render does not redraw the charts. */
    get charts() {
        const f = this.props.finance;
        if (this.cachedFor !== f) {
            this.cachedFor = f;
            // a colour per group; the small ones together, or the chart could not be read
            let positive = f.sales_categories.filter((r) => r.amount > 0);
            if (positive.length > PALETTE.length) {
                const small = positive.slice(PALETTE.length - 1);
                positive = [...positive.slice(0, PALETTE.length - 1),
                            { label: "Ostatní skupiny", amount: small.reduce((sum, r) => sum + r.amount, 0) }];
            }
            this.cached = {
                categories: positive.length ? doughnutConfig(positive, positive.map((_r, i) => PALETTE[i % PALETTE.length])) : null,
                payments: f.sales_payments.length ? doughnutConfig(f.sales_payments, f.sales_payments.map((_r, i) => PALETTE[i % PALETTE.length])) : null,
            };
        }
        return this.cached;
    }
    openProduct(row) { this.actions.openReceipts([["lines.product_id.product_tmpl_id", "=", row.id]], row.name); }
}

export class ExpensePanels extends Component {
    static template = "elite_finance.ExpensePanels";
    static components = { FinanceChart };
    static props = { finance: Object, period: Object, reload: Function };

    setup() {
        this.actions = useFinanceActions(() => this.props.finance, () => this.props.period, () => this.props.reload());
        this.money = money; this.sharePct = sharePct; this.periodLabel = periodLabel;
    }
    get chart() {
        const f = this.props.finance;
        if (this.cachedFor !== f) {
            this.cachedFor = f;
            const rows = f.expense_categories;
            this.cached = rows.length ? doughnutConfig(rows, rows.map((r) => r.color),
                (r) => this.actions.openExpenses([["category_id", "=", r.id]], r.label)) : null;
        }
        return this.cached;
    }
}
