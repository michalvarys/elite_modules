/** Opens a rustdesk:// link in the RustDesk client installed on this computer. */
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";

function rustdeskConnect(env, action) {
    const url = action.params?.url;
    if (!url || !url.startsWith("rustdesk://")) {
        return;
    }
    // act_url would turn the link into a path of this website; the browser hands a custom
    // scheme to the registered application instead.
    window.location.href = url;
    env.services.notification.add(
        _t("Opening RustDesk… If nothing happens, install RustDesk on this computer and set our server in it."),
        { type: "info" }
    );
}

registry.category("actions").add("varyshop_rustdesk_connect", rustdeskConnect);
