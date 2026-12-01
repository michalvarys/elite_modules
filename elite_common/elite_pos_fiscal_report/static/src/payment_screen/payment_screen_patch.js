/** @odoo-module */

import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { patch } from "@web/core/utils/patch";
import { useState } from "@odoo/owl";

// Payment lines already sent to a terminal keep their payment method.
const LOCKED_STATUS = ["waiting", "waitingCard", "waitingCapture", "done", "reversing", "reversed"];

patch(PaymentScreen.prototype, {
    setup() {
        super.setup();
        const alternatives = this.eliteAlternativeIds;
        this.eliteFiscal = useState({
            on: !this.currentOrder.payment_ids.some((line) => alternatives.has(line.payment_method_id?.id)),
        });
    },

    /** Ids of the non-fiscal alternatives of the till's payment methods. */
    get eliteAlternativeIds() {
        return new Set(
            this.pos.config.payment_method_ids.map((method) => method.nonfiscal_method_id?.id).filter(Boolean)
        );
    },

    get eliteHasNonfiscal() {
        return this.eliteAlternativeIds.size > 0;
    },

    /**
     * Fiscal: every method except the non-fiscal alternatives.
     * Non-fiscal: the alternatives and the other non-fiscal methods (e.g. customer account),
     * which are offered in both modes.
     */
    get elitePaymentMethods() {
        const alternatives = this.eliteAlternativeIds;
        return this.payment_methods_from_config.filter((method) => {
            if (alternatives.has(method.id)) {
                return !this.eliteFiscal.on;
            }
            return this.eliteFiscal.on || !method.fiscal_report;
        });
    },

    eliteCounterpart(method) {
        if (this.eliteFiscal.on) {
            return this.pos.config.payment_method_ids.find(
                (fiscal) => fiscal.nonfiscal_method_id?.id === method.id
            );
        }
        return method.nonfiscal_method_id;
    },

    /** Switch the offered methods and move the entered payments to their counterparts. */
    eliteToggleFiscal() {
        this.eliteFiscal.on = !this.eliteFiscal.on;
        for (const line of this.paymentLines) {
            if (LOCKED_STATUS.includes(line.payment_status)) {
                continue;
            }
            const counterpart = this.eliteCounterpart(line.payment_method_id);
            if (counterpart && this.pos.config.payment_method_ids.includes(counterpart)) {
                line.update({ payment_method_id: counterpart });
            }
        }
    },
});
