/** @odoo-module */

import { patch } from "@web/core/utils/patch";
import { RestaurantTable } from "@pos_restaurant/app/models/restaurant_table";
import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { PosStore } from "@point_of_sale/app/store/pos_store";

/**
 * Tables of different floors may share a number (IMI 1 and Jack 1 in one building): the floor's
 * "Označení stolů" goes before the number wherever the till names the table, on kitchen tickets
 * and receipts too.
 */
function withPrefix(table, name) {
    const prefix = table?.floor_id?.elite_table_prefix;
    return prefix ? `${prefix} ${name}` : name;
}

patch(RestaurantTable.prototype, {
    getName() {
        return withPrefix(this, super.getName(...arguments));
    },
});

patch(PosOrder.prototype, {
    getName() {
        const name = super.getName(...arguments);
        const table = this.config.module_pos_restaurant && this.getTable?.();
        return table ? withPrefix(table, name) : name;
    },
});

patch(PosStore.prototype, {
    getPrintingChanges(order) {
        const changes = super.getPrintingChanges(...arguments);
        if (order.table_id) {
            changes.table_name = order.table_id.getName();
        }
        return changes;
    },
    getReceiptHeaderData(order) {
        const json = super.getReceiptHeaderData(...arguments);
        if (this.config.module_pos_restaurant && order?.getTable?.()) {
            json.table = order.getTable().getName();
        }
        return json;
    },
});
