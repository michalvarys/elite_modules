import { _t } from "@web/core/l10n/translation";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { PasswordDialog } from "./password_dialog";

/** The till limits discounts only when a password is set on its config. */
export function discountLimitActive(config) {
    return Boolean(config.elite_discount_password_hash);
}

async function sha256Hex(text) {
    const data = new TextEncoder().encode(text);
    const digest = await crypto.subtle.digest("SHA-256", data);
    return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** Compares a typed password with the salted hash of the config (works offline). */
export async function checkDiscountPassword(config, password) {
    if (!crypto?.subtle) {
        return false;
    }
    const hash = await sha256Hex((config.elite_discount_password_salt || "") + password);
    return hash === config.elite_discount_password_hash;
}

/** Parses a numpad value ("12,5", "15", "") to a number; empty or invalid is 0. */
export function parseDiscount(value) {
    const number = parseFloat(String(value ?? "").replace(",", "."));
    return isNaN(number) ? 0 : number;
}

/**
 * Resolves true when `value` (%) may be applied: no password set, or up to the free limit, or the
 * right password typed. Above the maximum it shows a message and resolves false.
 */
export async function authorizeDiscount(pos, value) {
    const config = pos.config;
    if (!discountLimitActive(config) || value <= config.elite_discount_free_limit) {
        return true;
    }
    if (value > config.elite_discount_max) {
        pos.dialog.add(AlertDialog, {
            title: _t("Discount not allowed"),
            body: _t("The discount is above the maximum of %(max)s %.", { max: config.elite_discount_max }),
        });
        return false;
    }
    return new Promise((resolve) => {
        pos.dialog.add(
            PasswordDialog,
            {
                title: _t("Discount %(value)s % needs the password", { value }),
                check: (password) => checkDiscountPassword(config, password),
                getPayload: () => resolve(true),
            },
            { onClose: () => resolve(false) }
        );
    });
}
