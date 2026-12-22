import { _t } from "@web/core/l10n/translation";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { patch } from "@web/core/utils/patch";
import { NumberPopup } from "@point_of_sale/app/utils/input_popups/number_popup";
import { authorizeDiscount, discountLimitActive } from "./discount_limit";

// replaces the popup of pos_discount: presets above the numpad, password above the free limit
patch(ControlButtons.prototype, {
    async clickDiscount() {
        const config = this.pos.config;
        this.dialog.add(NumberPopup, {
            title: _t("Discount Percentage"),
            startingValue: config.discount_pc,
            presets: config.elite_discount_preset_values || [],
            lockAbove: discountLimitActive(config) ? config.elite_discount_free_limit : 100,
            getPayload: async (num) => {
                const val = Math.max(0, Math.min(100, this.env.utils.parseValidFloat(num.toString())));
                if (await authorizeDiscount(this.pos, val)) {
                    await this.apply_discount(val);
                }
            },
        });
    },
});
