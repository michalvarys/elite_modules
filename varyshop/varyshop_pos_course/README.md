# Varyshop – chody na pokladně

Restaurace: obsluha řadí položky do chodů (Chod 1, 2, 3…) a kuchyňský bon je ukáže pod nadpisy
`--- CHOD 1 ---`, `--- CHOD 2 ---`. Vše jde do kuchyně hned, chod jen říká, co připravit dřív.

## Na pokladně

- **Tlačítko „Chod N“** vedle „Poznámka pro kuchyň“: chod pro další přidané položky. Nabízí existující chody
  a jeden nový. Položky už v objednávce se tím nemění.
- **Štítek „Chod N“ u položky** (ukazuje se, jakmile objednávka má víc než jeden chod): klepnutím se
  položka přesune do jiného chodu. Jen dokud nebyla odeslaná do kuchyně (pak je štítek šedý).
- Stejné jídlo v různých chodech zůstane na dvou řádcích (nesloučí se).
- Objednávka je v panelu seřazená podle chodů.

## Bony do kuchyně

- Každá tiskárna přípravy dostane jen položky svých kategorií, **i při prvním odeslání stolu**. Starší
  sestavení Odoo 18 (Varyshop image) tisklo poprvé celou objednávku na každou tiskárnu, takže rozdělení
  na teplou a studenou kuchyň nefungovalo.
- Každý řádek bonu nese svůj chod. Nadpisy chodů tiskne aplikace Varyshop POS (od 1.3.1) i tisková fronta
  (`varyshop_pos_print_queue`).

## Nastavení

Pokladna → Konfigurace → Nastavení → **Chody** (u tiskáren přípravy). Zapíná se pro každou pokladnu
zvlášť; po změně obnovte pokladnu na zařízeních.

## Technicky

- `pos.order.line.course` (celé číslo, výchozí 1), načítá se do pokladny.
- `PosStore.printChanges()` je nahrazená vlastní verzí (podle novějšího Odoo 18): filtr podle kategorií
  tiskárny pro každý bon, řazení podle chodu a kategorie, `course` u každého řádku. Chod zrušených
  řádků se bere z `last_order_preparation_change`.
- Funguje v oficiálním Odoo 18 i ve Varyshop image (ověřeno v obou).

## Testy

```bash
docker exec odoo odoo -c /etc/odoo/odoo.conf -d TESTOVACI_DB -i varyshop_pos_course --test-tags /varyshop_pos_course --stop-after-init --http-port 8297
```
