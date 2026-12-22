/** @odoo-module */

import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { ReceiptHeader } from "@point_of_sale/app/screens/receipt_screen/receipt/receipt_header/receipt_header";

patch(ControlButtons.prototype, {
    /** Short label of the kitchen note button on the main bar of a restaurant till. */
    shortNoteLabel() {
        return _t("Note");
    },
});

patch(ReceiptHeader.prototype, {
    /** Table and guests in the bill header, in the same words in either image. */
    get eliteTableLabel() {
        const { table, customer_count } = this.props.data;
        if (!table) {
            return "";
        }
        return customer_count
            ? _t("Table %(number)s, Guests: %(count)s", { number: table, count: customer_count })
            : _t("Table %(number)s", { number: table });
    },
});
