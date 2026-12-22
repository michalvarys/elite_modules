import { NumberPopup } from "@point_of_sale/app/utils/input_popups/number_popup";

/** The global discount popup: preset buttons above the numpad; a preset fills the value. */
export class DiscountPresetPopup extends NumberPopup {
    static template = "elite_pos_discount_limit.DiscountPresetPopup";
    static props = {
        ...NumberPopup.props,
        presets: { type: Array, optional: true },
        lockAbove: { type: Number, optional: true },
    };
    static defaultProps = { ...NumberPopup.defaultProps, presets: [], lockAbove: 100 };

    formatPreset(value) {
        return `${String(value).replace(".", ",")} %`;
    }

    selectPreset(value) {
        this.numberBuffer.set(String(value));
    }
}
