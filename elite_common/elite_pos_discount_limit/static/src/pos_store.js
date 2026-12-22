import { PosStore } from "@point_of_sale/app/store/pos_store";
import { patch } from "@web/core/utils/patch";
import { authorizeDiscount, discountLimitActive, parseDiscount } from "./discount_limit";

// line discount (% on the numpad): typed digit by digit, so the password is asked once, when the value
// first exceeds the free limit; during that edit the line then accepts values up to the maximum
patch(PosStore.prototype, {
    async setDiscountFromUI(line, val) {
        const config = this.config;
        if (!discountLimitActive(config)) {
            return super.setDiscountFromUI(...arguments);
        }
        this.eliteDiscountUnlocked ??= new Set();
        this.eliteDiscountBefore ??= new WeakMap();
        if (String(this.numberBuffer.get() ?? "").length <= 1 || !this.eliteDiscountBefore.has(line)) {
            // first key of an edit: remember the discount to return to when it is refused; an unlock
            // holds only for the edit it was given in, the next edit asks again
            this.eliteDiscountBefore.set(line, line.get_discount());
            this.eliteDiscountUnlocked.delete(line.uuid);
        }
        const value = parseDiscount(val);
        const unlocked = this.eliteDiscountUnlocked.has(line.uuid) && value <= config.elite_discount_max;
        if (unlocked || (await authorizeDiscount(this, value))) {
            if (value > config.elite_discount_free_limit) {
                this.eliteDiscountUnlocked.add(line.uuid);
            }
            return super.setDiscountFromUI(...arguments);
        }
        line.set_discount(this.eliteDiscountBefore.get(line) || 0);
        this.numberBuffer.reset();
    },
});
