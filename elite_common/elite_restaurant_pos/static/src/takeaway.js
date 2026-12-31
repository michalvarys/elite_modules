/** @odoo-module */

import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";

/** Takeaway on or off the way pos_restaurant's button does it (fiscal position + takeaway flag). */
export function setTakeaway(pos, order, takeaway) {
    order.takeaway = takeaway;
    order.update({
        fiscal_position_id: takeaway ? pos.config.takeaway_fp_id : pos.config.default_fiscal_position_id ?? false,
    });
    if (typeof order.id === "number") {
        pos.data.write("pos.order", [order.id], { takeaway: !!takeaway });
    }
}

patch(ControlButtons.prototype, {
    /** Label of the dine in / takeaway switch on the main bar: the current mode. */
    get eliteTakeawayLabel() {
        return this.currentOrder?.takeaway ? _t("Till mode: takeaway") : _t("Till mode: dine in");
    },
});

patch(PaymentScreen.prototype, {
    /**
     * A payment method marked "always takeaway" (a delivery service) switches the order to takeaway
     * first, so it is taxed as a supply of goods even when the waiter forgot the switch. The total
     * does not change (prices include VAT), only the VAT split.
     */
    async addNewPaymentLine(paymentMethod) {
        const order = this.currentOrder;
        if (paymentMethod?.elite_takeaway_only && this.pos.config.takeaway && order && !order.takeaway) {
            setTakeaway(this.pos, order, true);
            this.notification.add(_t("The order was switched to takeaway for this payment."), { type: "info" });
        }
        return super.addNewPaymentLine(...arguments);
    },
});
