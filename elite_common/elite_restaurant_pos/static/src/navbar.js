/** @odoo-module */

import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { Navbar } from "@point_of_sale/app/navbar/navbar";

patch(Navbar.prototype, {
    /** Label of the table tab when no table is open. */
    get eliteTableTabLabel() {
        return _t("Table tab");
    },
});
