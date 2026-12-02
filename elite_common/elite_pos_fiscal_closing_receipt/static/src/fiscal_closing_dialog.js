/** @odoo-module */

import { Component, onWillStart, useState } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { patch } from "@web/core/utils/patch";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { Navbar } from "@point_of_sale/app/navbar/navbar";
import { EliteClosingReceipt } from "@elite_pos_closing_receipt/closing_receipt/closing_receipt";

/** Closing of the open session with fiscal payments only: preview and print. */
export class EliteFiscalClosingDialog extends Component {
    static template = "elite_pos_fiscal_closing_receipt.FiscalClosingDialog";
    static components = { Dialog, EliteClosingReceipt };
    static props = { close: Function };

    setup() {
        this.pos = usePos();
        this.printer = useService("printer");
        this.dialog = useService("dialog");
        this.state = useState({ data: null, error: "", withProducts: false, busy: false });
        onWillStart(() => this.load());
    }

    async load() {
        try {
            this.state.data = await this.pos.data.call("pos.session", "get_elite_fiscal_closing", [
                this.pos.session.id,
            ]);
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || String(error);
        }
    }

    get receiptProps() {
        return {
            data: this.state.data,
            cashier: this.pos.get_cashier()?.name || "",
            withProducts: this.state.withProducts,
            formatCurrency: (amount) => this.env.utils.formatCurrency(amount),
        };
    }

    async print() {
        if (this.state.busy || !this.state.data) {
            return;
        }
        this.state.busy = true;
        try {
            await this.printer.print(EliteClosingReceipt, this.receiptProps, { webPrintFallback: true });
        } catch (error) {
            this.dialog.add(AlertDialog, {
                title: _t("Uzávěrku se nepodařilo vytisknout"),
                body: _t("Chyba: %s", error?.message || String(error)),
            });
        } finally {
            this.state.busy = false;
        }
    }
}

patch(Navbar.prototype, {
    openEliteFiscalClosing() {
        this.env.services.dialog.add(EliteFiscalClosingDialog, {});
    },
});
