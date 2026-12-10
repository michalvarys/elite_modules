# POS EUR total Implementation Plan

**Goal:** Show the order total in EUR (fixed rate per till, default 22) on the payment screen and customer receipt.
**Architecture:** New module `elite_common/elite_pos_eur_total`: `pos.config.eur_rate` (+ settings field); OWL patch of `PosOrder` adds `getEurTotal()`, `export_for_printing` passes `eur_total`/`eur_rate`; template extensions of `point_of_sale.OrderReceipt` and `point_of_sale.PaymentScreen`.
**Spec:** docs/superpowers/specs/2026-12-10-pos-eur-total-design.md

## Global Constraints
- Odoo 18; code/xmlids/comments English, user-facing text Czech.
- EUR line smaller than the CZK total; rate empty/0 = no line; never touches payments/EET.

## Review Focus
- Rate 0 / unset → no EUR line (test).
- Negative rate rejected (SQL constraint test).
- Refund (negative total) → negative EUR shown, not hidden.
- Cash rounding: EUR computed from TOTAL (before rounding), same as payment screen big number.
- Odd rate (e.g. 24.35) displayed without trailing zeros.

### Task 1: module + rate field + settings (Python tests: default 22, constraint, settings related)
### Task 2: JS patch + templates; verify in real browser on a local DB (payment screen + receipt)
