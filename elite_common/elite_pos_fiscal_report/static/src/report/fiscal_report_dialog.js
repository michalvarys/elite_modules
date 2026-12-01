/** @odoo-module */

import { Component, useState } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { Navbar } from "@point_of_sale/app/navbar/navbar";
import { EliteFiscalReportReceipt } from "@elite_pos_fiscal_report/report/fiscal_report_receipt";

const MONTHS = ["leden", "únor", "březen", "duben", "květen", "červen", "červenec", "srpen", "září", "říjen",
    "listopad", "prosinec"];

export class EliteFiscalReportDialog extends Component {
    static template = "elite_pos_fiscal_report.FiscalReportDialog";
    static components = { Dialog };
    static props = { close: Function };

    setup() {
        this.pos = usePos();
        this.printer = useService("printer");
        this.dialog = useService("dialog");
        // The last 13 months, the previous month (the one usually handed to the accountant) preselected.
        const today = new Date();
        this.months = [];
        for (let back = 0; back < 13; back++) {
            const day = new Date(today.getFullYear(), today.getMonth() - back, 1);
            this.months.push({
                value: `${day.getFullYear()}-${day.getMonth() + 1}`,
                label: `${MONTHS[day.getMonth()]} ${day.getFullYear()}`,
            });
        }
        this.state = useState({ month: this.months[1].value, daily: false, busy: false });
    }

    async print() {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        const [year, month] = this.state.month.split("-").map(Number);
        let step = "data";
        try {
            const data = await this.pos.data.call("pos.config", "get_elite_fiscal_report", [
                this.pos.config.id,
                year,
                month,
                this.state.daily,
            ]);
            step = "print";
            await this.printer.print(
                EliteFiscalReportReceipt,
                {
                    data,
                    formatCurrency: (amount) => this.env.utils.formatCurrency(amount),
                },
                { webPrintFallback: true }
            );
            this.props.close();
        } catch (error) {
            console.error("Fiscal report failed at step", step, error);
            const detail = error?.data?.message || error?.message || String(error);
            this.dialog.add(AlertDialog, {
                title:
                    step === "data"
                        ? _t("Report se nepodařilo načíst ze serveru")
                        : _t("Report se nepodařilo vytisknout"),
                body: _t("Chyba: %s", detail),
            });
        } finally {
            this.state.busy = false;
        }
    }
}

patch(Navbar.prototype, {
    openEliteFiscalReport() {
        this.env.services.dialog.add(EliteFiscalReportDialog, {});
    },
});
