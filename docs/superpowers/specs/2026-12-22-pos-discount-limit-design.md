# POS discount limit (elite_pos_discount_limit) — design

## Intent
Staff must not give friends large discounts without supervision. A cashier may give a small
discount alone; anything above that needs a password known to the manager. No audit trail of
who unlocked a discount is needed (tills have no per-employee login; pos_hr is not installed).

## Goals
- Per till (pos.config), like Odoo's global discount: Jack and IMI use it, Loket does not.
- Global discount (pos_discount) popup: numpad stays, a row of preset buttons sits above it.
- Line discount ("%" on the numpad, `manual_discount`) is limited the same way.
- Value <= free limit: applied directly. free limit < value <= maximum: password asked each
  time. Value > maximum: refused with a message.
- Works offline.

## Non-goals
- Per-employee PINs, logging who approved a discount, remembering an unlock.
- Changing how pos_discount computes the discount line.

## Settings (pos.config, shown in res.config.settings, "Ceny" block)
Visible when global discount or line discount is enabled.
- **Discount presets**: many2many to a new model `pos.discount.preset` (field `value`, float %,
  display name "15 %"), widget `many2many_tags` (pills), creatable inline. Default presets
  10, 15, 20, 25, 30, 40, 50, 70.
- **Free discount limit** (%), default 10.
- **Maximum discount** (%), default 70.
- **Discount password**: entered in settings, stored only as a salted SHA-256 hash on
  pos.config. Empty password = limits off (current behaviour).

## Till behaviour
- Global discount: number popup with preset buttons above the numpad; presets above the free
  limit show a lock icon. A preset fills the numpad value; the cashier confirms.
- Line discount: when the "%" mode value typed exceeds the free limit, the till asks for the
  password before the discount stays on the line; on a wrong password/cancel it reverts to the
  previous discount. Above the maximum it is refused.
- Password check happens in the browser against the hash (salt + hash loaded with pos.config),
  so it works without connection; the plain password never reaches the till.

## Approaches
- A: preset buttons only — fast, but no arbitrary values.
- B: numpad only with a threshold — flexible, slower, typo-prone.
- **Chosen (user): numpad with configurable presets above it** — fast common values, still any value.

## Decided by Claude
- One password per till for both discount kinds.
- Defaults 10 / 70 %, presets 10–70.
- Module in elite_common, code in English, Czech translations in i18n/cs.po.
- Must work on both the Varyshop fork image and official odoo:18 (prod runs official).
