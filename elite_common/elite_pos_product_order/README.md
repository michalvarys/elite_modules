# Elite – řazení produktů v pokladně

V pokladně jde mít důležité a nejprodávanější produkty na začátku místo řazení podle abecedy.

**Nastavení:** Pokladna → Nastavení → Produkty a kategorie pokladny:

- **Oblíbené produkty první:** produkty označené hvězdičkou (oblíbené, v seznamu i formuláři
  produktu) se ukážou před ostatními.
- **Řazení produktů:** *Podle názvu* (jako v Odoo), nebo *Podle prodejnosti*: nejdřív produkty,
  kterých se v této pokladně za posledních N dní (výchozí 90) prodalo nejvíc kusů, neprodávané
  na konci podle názvu; nebo *Podle pořadí produktů*: jak jsou produkty seřazené v seznamu produktů
  (pole Pořadí, přetažením v seznamu), při shodě podle názvu. Hodí se, když má obsluha mít
  položky v pevném pořadí, např. piva od 0,5 l po 1,5 l.

Obojí jde kombinovat: oblíbené první, mezi nimi i mezi ostatními podle prodejnosti nebo pořadí, při shodě podle
názvu. Platí pro všechny produkty i pro vybranou kategorii; při hledání zůstává pořadí podle
shody s hledaným textem, jako v Odoo.

Prodejnost se spočítá při otevření (načtení) pokladny z dokončených objednávek této pokladny.
Odoo ukazuje v mřížce nejvýš 100 produktů; modul je seřadí ještě před tímto omezením, takže
oblíbené a nejprodávanější se vždy ukážou.

Modul se neinstaluje sám: `-i elite_pos_product_order`.
