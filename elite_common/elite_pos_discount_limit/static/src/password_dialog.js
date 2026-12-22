import { Component, useRef, useState, onMounted } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";

/** Asks for the discount password; calls getPayload only when `check` accepts it. */
export class PasswordDialog extends Component {
    static template = "elite_pos_discount_limit.PasswordDialog";
    static components = { Dialog };
    static props = {
        title: String,
        check: Function,
        getPayload: Function,
        close: Function,
    };

    setup() {
        this.state = useState({ password: "", wrong: false, busy: false });
        this.input = useRef("input");
        onMounted(() => this.input.el?.focus());
    }

    async confirm() {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        const ok = await this.props.check(this.state.password);
        this.state.busy = false;
        if (!ok) {
            this.state.wrong = true;
            this.state.password = "";
            this.input.el?.focus();
            return;
        }
        this.props.getPayload();
        this.props.close();
    }

    onKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.confirm();
        }
    }
}
