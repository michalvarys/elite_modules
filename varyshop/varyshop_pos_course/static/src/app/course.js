/*
 * Courses (Course 1, 2, 3…) on restaurant tills and kitchen tickets that carry them.
 *
 * - Every order line has a course (server field pos.order.line.course, default 1).
 * - The order remembers the course new items go to (uiState.currentCourse).
 * - printChanges() is replaced: each preparation printer gets only the items of its categories,
 *   also on the first ticket of an order, and every ticket line carries its course for the
 *   Varyshop POS app / print queue (see the app's kitchen.js).
 */
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { PosStore } from "@point_of_sale/app/store/pos_store";
import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { PosOrderline } from "@point_of_sale/app/models/pos_order_line";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { SelectionPopup } from "@point_of_sale/app/utils/input_popups/selection_popup";
import { makeAwaitable } from "@point_of_sale/app/store/make_awaitable_dialog";
import { OrderSummary } from "@point_of_sale/app/screens/product_screen/order_summary/order_summary";

export function lineCourse(line) {
    const course = parseInt(line?.course, 10);
    return course > 0 ? course : 1;
}

/** Course of a ticket line: from the live order line, else from what was last sent. */
function changeCourse(order, change) {
    const live = change.uuid && order.models["pos.order.line"].getBy("uuid", change.uuid);
    if (live) {
        return lineCourse(live);
    }
    const sent = Object.values(order.last_order_preparation_change?.lines || {}).find(
        (l) => l.uuid && l.uuid === change.uuid
    );
    return lineCourse(sent);
}

patch(PosOrderline.prototype, {
    can_be_merged_with(orderline) {
        return super.can_be_merged_with(...arguments) && lineCourse(this) === lineCourse(orderline);
    },
    /** Already sent to the kitchen (at least partly). */
    get isSentToPreparation() {
        return Object.values(this.order_id?.last_order_preparation_change?.lines || {}).some(
            (l) => l.uuid === this.uuid
        );
    },
});

patch(PosOrder.prototype, {
    get maxCourse() {
        return Math.max(1, ...this.lines.map(lineCourse));
    },
    get currentCourse() {
        return this.uiState?.currentCourse || this.maxCourse;
    },
    setCurrentCourse(course) {
        this.uiState.currentCourse = course;
    },
    /** Show courses on this order: switched on for the till and more than one course in play. */
    get usesCourses() {
        return !!this.config.varyshop_courses && (this.maxCourse > 1 || this.currentCourse > 1);
    },
    getSortedOrderlines() {
        const lines = super.getSortedOrderlines(...arguments);
        if (!this.usesCourses) {
            return lines;
        }
        // Stable sort: inside a course the original order (and combo children after parents) stays.
        return lines
            .map((line, index) => ({ line, index }))
            .sort((a, b) => lineCourse(a.line) - lineCourse(b.line) || a.index - b.index)
            .map((x) => x.line);
    },
    updateLastOrderChange() {
        const result = super.updateLastOrderChange(...arguments);
        for (const line of this.lines) {
            const sent = this.last_order_preparation_change.lines[line.preparationKey];
            if (sent) {
                sent.course = lineCourse(line);
            }
        }
        return result;
    },
});

patch(PosStore.prototype, {
    async addLineToOrder(vals, order, opts = {}, configure = true) {
        const target = order || this.get_order();
        if (this.config.varyshop_courses && target && vals && vals.course === undefined) {
            vals = { ...vals, course: target.currentCourse };
        }
        const line = await super.addLineToOrder(vals, order, opts, configure);
        if (line && line.combo_line_ids?.length) {
            for (const child of line.combo_line_ids) {
                child.course = lineCourse(line);
            }
        }
        return line;
    },

    /**
     * Replaces Odoo's printChanges(): one ticket per printer with only the items of the printer's
     * categories (older Odoo 18 builds printed the whole order to every printer on the first send),
     * lines sorted by course, then by category, each line carrying its course.
     */
    async printChanges(order, orderChange) {
        let isPrinted = false;
        const unsuccedPrints = [];
        const withCourse = (list) =>
            (list || []).map((change) => ({ ...change, course: changeCourse(order, change) }));
        const isCombo = (change) =>
            change.isCombo || this.models["product.product"].get(change.product_id)?.type === "combo";
        const sortKey = (change) => [
            change.course,
            isCombo(change) ? 0 : 1,
            change.pos_categ_sequence || 0,
            change.pos_categ_id || 0,
        ];
        const compare = (a, b) => {
            const ka = sortKey(a);
            const kb = sortKey(b);
            for (let i = 0; i < ka.length; i++) {
                if (ka[i] !== kb[i]) {
                    return ka[i] - kb[i];
                }
            }
            return 0;
        };
        const change = {
            ...orderChange,
            new: withCourse(orderChange.new).sort(compare),
            cancelled: withCourse(orderChange.cancelled),
            noteUpdated: withCourse(orderChange.noteUpdated),
        };
        const usesCourses = order.usesCourses;

        for (const printer of this.unwatched.printers) {
            const changes = this._getPrintingCategoriesChanges(
                printer.config.product_categories_ids,
                change
            );
            const anyNew = changes.new.length > 0;
            const diningModeUpdate = change.modeUpdate;
            const lines = (list) => list.map((l) => ({ ...l, usesCourses }));
            if (diningModeUpdate || anyNew) {
                const printed = await this.printReceipts(
                    order,
                    printer,
                    "New",
                    lines(changes.new),
                    true,
                    diningModeUpdate
                );
                if (printed) {
                    isPrinted = true;
                } else {
                    unsuccedPrints.push(_t("Detailed Receipt"));
                }
                changes.new = [];
            }
            const toPrint = this.preparePrintingData(order, changes);
            for (const [key, value] of Object.entries(toPrint)) {
                const printed = await this.printReceipts(order, printer, key, lines(value), false);
                if (printed) {
                    isPrinted = true;
                } else {
                    unsuccedPrints.push(key);
                }
            }
            // The order note is on the "New" ticket already; otherwise it gets a ticket of its own.
            if (change.generalNote && !anyNew) {
                const printed = await this.printReceipts(order, printer, "Message", []);
                if (printed) {
                    isPrinted = true;
                } else {
                    unsuccedPrints.push(_t("General Message"));
                }
            }
        }

        if (unsuccedPrints.length) {
            this.dialog.add(AlertDialog, {
                title: _t("Printing failed"),
                body: _t("Failed in printing %s changes of the order", unsuccedPrints.join(", ")),
            });
        }
        return isPrinted;
    },
});

/** Popup with Course 1 … (max + 1); resolves to the chosen course or undefined. */
async function chooseCourse(component, order, title, current) {
    const next = order.maxCourse + 1;
    const list = [];
    for (let course = 1; course <= next; course++) {
        list.push({
            id: course,
            label: course === next ? _t("Course %s (new)", course) : _t("Course %s", course),
            isSelected: course === current,
            item: course,
        });
    }
    return makeAwaitable(component.dialog, SelectionPopup, { title, list });
}

patch(ControlButtons.prototype, {
    /** "Course 2" through its own msgid: the bare word "Course" is translated as „Kurz“ by other apps. */
    courseLabel(course) {
        return _t("Course %s", course);
    },
    /** Course for the next items; lines already in the order keep theirs. */
    async clickCourse() {
        const order = this.pos.get_order();
        if (!order) {
            return;
        }
        const course = await chooseCourse(this, order, _t("Course for next items"), order.currentCourse);
        if (course) {
            order.setCurrentCourse(course);
        }
    },
});

patch(OrderSummary.prototype, {
    /** "Course 2" through its own msgid: the bare word "Course" is translated as „Kurz“ by other apps. */
    courseLabel(course) {
        return _t("Course %s", course);
    },
    /** Tap on a line's course badge: move the line (not yet sent to the kitchen) to another course. */
    async clickLineCourse(line) {
        const order = this.currentOrder;
        if (!order || !line || line.isSentToPreparation) {
            return;
        }
        const course = await chooseCourse(
            this,
            order,
            _t("Course for %s", line.get_full_product_name()),
            lineCourse(line)
        );
        if (!course) {
            return;
        }
        line.course = course;
        for (const child of line.combo_line_ids || []) {
            child.course = course;
        }
    },
});
