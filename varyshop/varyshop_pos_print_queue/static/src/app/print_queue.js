/*
 * Preparation printers of type "varyshop_queue": instead of printing on this device, the ticket
 * is stored on the server (pos.print.job) and printed by the Varyshop POS app on the till.
 * Works from any device that can reach Odoo (phone on mobile data, tablet, another till).
 */
import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { BasePrinter } from "@point_of_sale/app/printer/base_printer";
import { changesToOrder } from "@point_of_sale/app/models/utils/order_change";

export const QUEUE_PRINTER_TYPE = "varyshop_queue";

/** Placeholder printer: the real printing happens on the till, so nothing to do here. */
export class QueuePrinter extends BasePrinter {
    async printReceipt() {
        return { successful: true };
    }
    openCashbox() {}
}

function names(list) {
    return (list || [])
        .map((a) => (a && typeof a === "object" ? a.name || a.display_name || "" : String(a || "")))
        .filter(Boolean);
}

/** Ticket data in the format the Varyshop POS app prints (see the app's kitchen.js). */
export function ticketPayload(order, printer, title, lines, fullReceipt, diningModeUpdate) {
    const config = printer.config || {};
    const table = order.table_id;
    return {
        printer: { id: config.id, name: config.name || "" },
        title,
        full: !!fullReceipt,
        diningModeUpdate: !!diningModeUpdate,
        table: table ? String(table.table_number || table.name || "") : "",
        floor: table?.floor_id?.name || "",
        customerCount: order.customer_count || 0,
        config: order.config_id?.name || "",
        tracking: order.tracking_number || "",
        takeaway: !!(order.config_id?.takeaway && order.takeaway),
        employee: order.employee_id?.name || order.user_id?.name || "",
        note: order.general_note || "",
        sentAt: new Date().toISOString(),
        lines: (lines || []).map((l) => ({
            qty: l.quantity,
            name: l.basic_name || l.name || l.product_id?.name || "",
            combo: !!l.isCombo,
            note: l.note || "",
            attrs: names(l.attribute_value_ids),
        })),
    };
}

function deviceLabel() {
    const ua = navigator.userAgent || "";
    const kind = /VaryshopPOS|Electron/.test(ua)
        ? "Varyshop POS"
        : /Android/.test(ua)
        ? "Android"
        : /iPhone|iPad/.test(ua)
        ? "iOS"
        : /Windows/.test(ua)
        ? "Windows"
        : "browser";
    return kind;
}

patch(PosStore.prototype, {
    get hasQueuePrinters() {
        return (this.unwatched.printers || []).some((p) => p.config?.printer_type === QUEUE_PRINTER_TYPE);
    },

    /**
     * Odoo starts printChanges() without waiting for it and right after rewrites the order's
     * last_order_preparation_change, which printChanges() still reads for the next printers. With
     * the server round trip of the queue that race shows (later printers got a different ticket),
     * so here the printing is awaited. Same body as Odoo's, plus the await.
     */
    async sendOrderInPreparation(order, cancelled = false) {
        if (!this.hasQueuePrinters) {
            return super.sendOrderInPreparation(...arguments);
        }
        if (this.printers_category_ids_set.size) {
            try {
                const orderChange = changesToOrder(order, false, this.orderPreparationCategories, cancelled);
                await this.printChanges(order, orderChange);
            } catch (e) {
                console.info("Failed in printing the changes in the order", e);
            }
        }
    },

    create_printer(config) {
        if (config.printer_type === QUEUE_PRINTER_TYPE) {
            return new QueuePrinter();
        }
        return super.create_printer(...arguments);
    },

    async printReceipts(order, printer, title, lines, fullReceipt = false, diningModeUpdate) {
        if (printer?.config?.printer_type !== QUEUE_PRINTER_TYPE) {
            return super.printReceipts(...arguments);
        }
        const payload = ticketPayload(order, printer, title, lines, fullReceipt, diningModeUpdate);
        try {
            await this.data.call("pos.print.job", "create_from_ui", [
                [
                    {
                        printer_id: printer.config.id,
                        config_id: this.config.id,
                        order_id: typeof order.id === "number" ? order.id : false,
                        payload,
                        source: (this.get_cashier?.()?.name || "") + " · " + deviceLabel(),
                    },
                ],
            ]);
            return true;
        } catch (error) {
            console.error("Print queue: the ticket could not be sent to the server", error);
            return false;
        }
    },
});
