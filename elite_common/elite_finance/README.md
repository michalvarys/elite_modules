# Výdaje a přehled příjmů

Odoo 18 modul, společný základ pro pobočky. Používá ho Herna (`elite_arena_ggleap`) a Trafika
(`elite_trafika_finance`). Sám nemá v menu aplikaci, nainstaluje se spolu s modulem pobočky.

## Výdaje

Zapisují se ručně, stejně jako v Elite Vet: popis, datum, kategorie, částka s DPH, sazba DPH, dodavatel,
číslo dokladu a způsob platby. Fotka nebo PDF dokladu se přikládá sponkou u otevřeného výdaje. Filtr
*Bez přiloženého dokladu* najde výdaje, kde chybí.

- **Opakovat měsíčně do:** při založení zkopíruje výdaj na stejný den každého dalšího měsíce, nejvýš 36krát. Každá kopie je samostatný výdaj.
- **Kategorie** jsou společné pro všechny provozy a jdou upravit v Konfiguraci včetně barvy v grafu.

## Výpočet

- **Prodej** jsou položky účtenek z pokladny ve stavu zaplaceno, zaúčtováno nebo vyfakturováno, včetně DPH. Vratky se odečtou.
- **Zbývá** = prodej − výdaje, obojí včetně DPH. Je to přehled o penězích, ne účetní výsledek: DPH, kterou firma odvede, zapište jako výdaj v kategorii *Daně a poplatky*.
- Počítají se jen výdaje zapsané v Odoo. Nákupní ceny prodaného zboží se neodečítají, zboží se počítá výdajem za nákup.
- Dny jsou v časovém pásmu uživatele, výchozí je Europe/Prague.

## Provoz (`elite.finance.unit`)

Každá pobočka má jeden provoz s firmou, pokladnami a skupinou uživatelů, která vidí jeho výdaje. Uživatel
Trafiky tak nevidí výdaje Herny a naopak. Prázdné *Pokladny* znamenají všechny pokladny firmy. Provoz bez
firmy neukáže žádný prodej.

## Další pobočka

Vzor je `elite_trafika_finance`: vlastní skupina uživatelů, záznam provozu, volání `_link_company`
a klientská akce `elite_finance.dashboard` s parametry `unit` (xmlid provozu) a `title`.

## Testy

```bash
docker exec odoo odoo -d <testovací_db> -i elite_trafika_finance --test-tags /elite_finance,/elite_trafika_finance \
    --stop-after-init --http-port 8079
```
