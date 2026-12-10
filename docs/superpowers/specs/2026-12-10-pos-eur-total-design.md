# POS: total in EUR on screen and receipt — design

Approved 2026-12-10.

## Intent

Guests in the Elite tills (IMI, Jack, Loket, Arena, Trafika) may pay in euro
cash. The cashier needs to see how much that is, and show the guest proof.
The rate is chosen by Elite (now 22 CZK/EUR), not the ČNB rate.

## Goals

- Payment screen: under the amount due, a small grey line with the total in EUR.
- Customer receipt: under TOTAL, a smaller line `12,50 € (kurz 22 Kč/€)`.
- Rate set per till (pos.config), default 22; empty/0 = no EUR line.

## Non-goals

- No EUR payment method, no change in payments, EET, closing or reports.
  Euros in the drawer are still converted by hand at closing.
- No use of res.currency rates (a fixed 22 would mix with real accounting rates).

## Approaches

- A (chosen): informative line only — small, fast, covers the cashier's need.
- B: separate "Hotově EUR" payment with EUR counting at closing — Odoo 18 POS
  has no foreign-currency payments, much more work; revisit if manual closing
  conversion becomes a problem.

## Design

- New module `elite_common/elite_pos_eur_total` (depends point_of_sale).
- `pos.config.eur_rate` (Float, default 22.0) + related field in POS settings.
- JS: `pos.config.eur_rate` loaded with config; amount = total / rate rounded
  to 0.01; patch payment screen and OrderReceipt templates.
- Deploy to elite-company.cz after OK; Arena/Trafika (live) only after a
  separate confirmation.
