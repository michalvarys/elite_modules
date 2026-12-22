import { NumberPopup } from "@point_of_sale/app/utils/input_popups/number_popup";
import { patch } from "@web/core/utils/patch";

// The global discount popup gets preset buttons above the numpad. NumberPopup itself is extended
// (not subclassed): official Odoo lets the hardware keyboard reach the popup only when the dialog
// component is named "NumberPopup".
NumberPopup.props = {
    ...NumberPopup.props,
    presets: { type: Array, optional: true },
    lockAbove: { type: Number, optional: true },
};

patch(NumberPopup.prototype, {
    formatPreset(value) {
        return `${String(value).replace(".", ",")} %`;
    },
    selectPreset(value) {
        this.numberBuffer.set(String(value));
    },
    isPresetLocked(value) {
        return this.props.lockAbove !== undefined && value > this.props.lockAbove;
    },
});
