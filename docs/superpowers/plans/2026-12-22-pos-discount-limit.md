# POS discount limit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Per-till discount presets above the numpad, free limit, maximum and password for global and line discounts.

**Architecture:** New module `elite_common/elite_pos_discount_limit` (depends `pos_discount`, `elite_pos_l10n_cs`). Python: preset model, config fields, password hash, settings fields, POS data loading. JS: own popup subclassing NumberPopup with preset row; patch `ControlButtons.clickDiscount` (global) and `PosStore.setDiscountFromUI` (line); a password dialog; check via `crypto.subtle` SHA-256.

**Tech Stack:** Odoo 18 (Varyshop fork image + official odoo:18), OWL, Python unittest (TransactionCase).

**Spec:** docs/superpowers/specs/2026-12-22-pos-discount-limit-design.md

## Global Constraints
- Code, xmlids, comments in English; Czech only in i18n/cs.po (user-facing).
- Must run unchanged on fork (`imi-local`, :8197) and official odoo:18; hook only `ControlButtons.clickDiscount`, `PosStore.setDiscountFromUI`, `NumberPopup` (present in both).
- Empty password ⇒ no limits (behaviour as today).
- Plain password never stored nor sent to the till.
- Defaults: free limit 10, maximum 70, presets 10,15,20,25,30,40,50,70.

## Review Focus
- Typing a line discount digit by digit ("1"→"15"): password asked once when the value first exceeds the limit, not per keystroke.
- Wrong password / cancel on a line discount: line returns to its previous discount, numpad buffer reset.
- Value above maximum (global or line): refused with a message, nothing applied.
- Till with password empty: popup still shows presets, no locks, no prompts.
- Decimal comma input ("12,5") parsed with `env.utils.parseValidFloat` as Odoo does.

---

### Task 1: Backend — model, config fields, password hash, settings, POS loading

**Files:**
- Create: `elite_common/elite_pos_discount_limit/__manifest__.py`, `__init__.py`, `models/__init__.py`, `models/discount_preset.py`, `models/pos_config.py`, `models/res_config_settings.py`, `security/ir.model.access.csv`, `data/discount_preset_data.xml`, `views/res_config_settings_views.xml`, `tests/__init__.py`, `tests/test_discount_limit.py`

**Interfaces (Produces):**
- Model `pos.discount.preset`: `value` Float (required, 0<value<=100, unique), `_rec_name` computed display "15 %", order `value`.
- `pos.config`: `elite_discount_preset_ids` M2m preset (default all data presets), `elite_discount_free_limit` Float=10, `elite_discount_max` Float=70, `elite_discount_password_salt` Char, `elite_discount_password_hash` Char, `elite_discount_preset_values` Json computed (sorted list of floats), method `_elite_set_discount_password(password: str)` (empty → clears salt+hash; else random 16-byte hex salt, hash = sha256(salt + password).hexdigest()).
- `pos.config._load_pos_data_fields` extended with the 5 fields above minus the M2m (preset values via the computed field).
- `res.config.settings`: related `pos_elite_discount_preset_ids`, `pos_elite_discount_free_limit`, `pos_elite_discount_max` (readonly=False), non-stored `pos_elite_discount_password` Char (inverse/`set_values` calls `_elite_set_discount_password` only when filled), `pos_elite_discount_password_set` Boolean (related bool of hash) to show "heslo nastaveno".
- Settings view: block inside pos "Ceny" next to global discount, visible `pos_module_pos_discount or pos_manual_discount`; presets `widget="many2many_tags"` with create; password `password="True"`.
- Constraint on config: `0 <= free_limit <= max <= 100`.

- [ ] Step 1: tests `test_hash_roundtrip` (set "1234" → hash == sha256(salt+"1234"), salt len 32; set "" → both False), `test_limits_constraint` (free 20 > max 10 raises ValidationError), `test_pos_data_fields` (`_load_pos_data_fields(config.id)` contains the 5 field names), `test_preset_values_sorted` ([70,10,15] → [10.0,15.0,70.0]), `test_settings_password_not_stored` (set via settings, `pos_elite_discount_password` read back empty, hash set).
- [ ] Step 2: run `docker exec imi-local odoo -d imi_local -i elite_pos_discount_limit --test-tags /elite_pos_discount_limit --stop-after-init` (with DB args) → FAIL (module missing).
- [ ] Step 3: implement files above.
- [ ] Step 4: rerun → 0 failed.
- [ ] Step 5: commit "POS discount limit: presets, limits and password on the till".

### Task 2: Till — preset popup, password dialog, global + line checks

**Files:**
- Create: `static/src/discount_limit.js` (helpers), `static/src/discount_popup.js` + `.xml`, `static/src/password_dialog.js` + `.xml`, `static/src/control_buttons.js`, `static/src/pos_store.js`, `static/src/discount_popup.scss`
- Manifest assets: `point_of_sale._assets_pos: elite_pos_discount_limit/static/src/**/*`

**Interfaces:**
- `discount_limit.js`: `async checkDiscountPassword(config, password) -> bool` (SHA-256 hex of salt+password via `crypto.subtle`, compare to hash); `discountLimitActive(config) -> bool` (hash set); `async authorizeDiscount(pos, dialog, value) -> bool` — no hash or value<=free → true; value>max → AlertDialog "Sleva nad maximum (%s %)" → false; else open PasswordDialog, false on cancel/wrong (wrong shows "Špatné heslo" and lets retry inside the dialog).
- `DiscountPresetPopup extends NumberPopup`, template `elite_pos_discount_limit.DiscountPresetPopup` = NumberPopup template + row of buttons from `props.presets` (array of floats) above the input; button sets `numberBuffer.set(String(value))`; lock icon `fa-lock` when `props.lockAbove` < value.
- `PasswordDialog` props `{title, check: async (pwd)=>bool, getPayload, close}`; input type=password, autofocus, enter confirms.
- `ControlButtons.clickDiscount` (patch; module loads after pos_discount): opens DiscountPresetPopup with `startingValue: config.discount_pc`, `presets: config.elite_discount_preset_values`, `lockAbove: hash ? free_limit : 100`; on payload parse value as pos_discount does, `if (await authorizeDiscount(...)) this.apply_discount(val)`.
- `PosStore.setDiscountFromUI(line, val)` (patch): parse; if `authorizeDiscount` passes, or line.uuid already in `this.eliteUnlockedLines` (Set) and value<=max → super; on authorization add uuid to the set; on refusal `line.set_discount(previous)` and `numberBuffer.reset()`.

- [ ] Step 1: install/upgrade on imi_local, enable on IMI till (password set via settings UI in headless Chrome).
- [ ] Step 2: headless playwright script (scratchpad) checks, on fork :8197: presets visible above numpad; 10 % applies without prompt; 15 % prompts, wrong password refuses, right applies discount line; 80 typed refused; line "%": typing 1,5 prompts once, cancel restores 0 %; password empty ⇒ no prompts. Zero console errors.
- [ ] Step 3: repeat on official odoo:18 temp DB (container `odoo`), drop DB afterwards.
- [ ] Step 4: commit "POS discount limit: preset popup and password on the till".

### Task 3: Czech + docs
**Files:** `i18n/cs.po`, `README.md`
- [ ] cs.po for all user-facing strings (field labels, help, "Discount presets"→"Předvolby slev", "Free discount limit (%)"→"Volná hladina slevy (%)", "Maximum discount (%)"→"Maximální sleva (%)", "Discount password"→"Heslo ke slevám", "Wrong password"→"Špatné heslo", "Discount above the maximum of %s %"→"Sleva je nad maximem %s %", "Enter the discount password"→"Zadejte heslo ke slevě"); verify in Czech UI; README in Czech for staff/manager.
- [ ] Commit "POS discount limit: Czech texts and README".
