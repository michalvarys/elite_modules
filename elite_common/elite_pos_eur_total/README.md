# Elite - celkem v EUR na účtence

Hosté mohou na prodejnách platit v eurech. Pokladna proto pod celkovou částkou ukáže menším písmem
částku v eurech podle kurzu, který si zvolíte (ne podle kurzu ČNB):

- **platební obrazovka**: šedý řádek pod částkou k zaplacení, např. `18,14 € (kurz 22 Kč/€)`,
- **účtenka**: stejný řádek pod `CELKEM` – důkaz přepočtu pro hosta.

## Nastavení

Prodejní místa → Konfigurace → Nastavení → zvolit pokladnu → blok **Platba** → **Kurz EUR na účtence**
(1 € = … Kč, výchozí 22). Hodnota 0 řádek v eurech vypne. Po změně je potřeba pokladnu znovu načíst.

## Co modul nedělá

Nemění platby, EET, uzávěrku ani reporty. Platba v eurech se dál zadává jako hotovost v Kč
a eura v pokladně se při uzávěrce přepočítávají ručně.

## Technicky

- `pos.config.eur_rate` (Float, výchozí 22, `CHECK(eur_rate >= 0)`), v nastavení `pos_eur_rate`.
- `static/src/eur_total.js`: `PosOrder.getEurTotalText()` (základ = `getTotalDue()`, zaokrouhleno na centy),
  `export_for_printing()` přidává `eur_total_text`.
- `static/src/eur_total.xml`: rozšíření `point_of_sale.OrderReceipt` (za první `.pos-receipt-amount` = řádek CELKEM; funguje v oficiálním Odoo 18 i ve Varyshop image)
  a `point_of_sale.PaymentScreenDue` (za `.total`).
