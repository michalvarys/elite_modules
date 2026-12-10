import { patch } from "@web/core/utils/patch";
import { formatFloat } from "@web/core/utils/numbers";
import { PosOrder } from "@point_of_sale/app/models/pos_order";

/** "12,50 € (kurz 22 Kč/€)" for a CZK amount, or "" when the till shows no EUR. */
export function formatEurTotal(amount, rate, currencySymbol) {
    if (!rate || rate <= 0) {
        return "";
    }
    const eur = Math.round((amount / rate) * 100) / 100;
    const eurText = formatFloat(eur, { digits: [69, 2] });
    const rateText = formatFloat(rate, { digits: [69, 4], trailingZeros: false });
    return `${eurText} € (kurz ${rateText} ${currencySymbol}/€)`;
}

patch(PosOrder.prototype, {
    /** Total in EUR as shown under TOTAL; same base as the payment screen's big number. */
    getEurTotalText() {
        return formatEurTotal(this.getTotalDue(), this.config.eur_rate, this.currency.symbol);
    },
    export_for_printing() {
        const result = super.export_for_printing(...arguments);
        result.eur_total_text = this.getEurTotalText();
        return result;
    },
});
