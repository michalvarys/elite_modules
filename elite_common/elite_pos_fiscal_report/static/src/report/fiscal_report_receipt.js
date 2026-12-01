/** @odoo-module */

import { Component } from "@odoo/owl";

export class EliteFiscalReportReceipt extends Component {
    static template = "elite_pos_fiscal_report.FiscalReportReceipt";
    static props = {
        data: Object,
        formatCurrency: Function,
    };

    money(value) {
        return this.props.formatCurrency(value || 0);
    }

    rate(value) {
        return new Intl.NumberFormat("cs-CZ", { maximumFractionDigits: 2 }).format(value || 0) + " %";
    }
}
