
„Zavřeno" má zaškrtnutou **Celodenní poznámku**, takže se u něj nezadává lékařka
ani čas. Stejně se dá založit i `Den otevřených dveří` nebo `Sanitární den`.
# elite_modules

Odoo 18 moduly a Docker sestava, která je používá. Moduly jsou seřazené
po projektech.

```
elite_modules/
├── docker-compose.yml     Odoo 18 + PostgreSQL
├── config/odoo.conf       addons_path, připojení k databázi
├── elite_common/          společné moduly všech poboček
│   ├── elite_pos_l10n_cs/    Úplný český překlad pokladny
│   ├── elite_pos_mobile/     Kategorie pokladny na mobilu
│   ├── elite_pos_payment_color/  Barvy a rozložení tlačítek plateb v pokladně
│   └── elite_pos_product_order/  Oblíbené první a řazení produktů podle prodejnosti
├── elite_vet/             klinika Elite Vet
│   ├── elite_vet_calendar/   Rozpis služeb lékařů
│   ├── elite_vet_reservation/   Rezervační kalendář (nahrazuje WinVet)
│   └── elite_vet_team/       Stránka Náš tým
├── elite_arena/           herna Elite Arena
│   └── elite_arena_ggleap/   Data z ggLeapu a přehled herny
├── elite_trafika/         trafika Elite Trafika
│   ├── elite_trafika_pos/    Pokladna: zboží z Dotykačky, sklad, DPH
│   ├── elite_trafika_dotykacka/  Prodeje a sklad z Dotykačky
│   └── elite_trafika_dotykacka_update/  Novější prodeje z Dotykačky
└── varyshop/              značka Varyshop místo Odoo (pro oficiální odoo:18)
    └── varyshop_brand/       Logo Varyshop všude, doplňky pro pokladnu, web a portál
```

Celý repozitář je v kontejneru namountovaný do `/mnt/modules`.

**Nový modul stejného projektu** = nová podsložka v `elite_vet/`. Nic se nenastavuje.

**Nový projekt** = nová složka vedle `elite_vet/` a jeden záznam navíc
v `addons_path` v [config/odoo.conf](config/odoo.conf):

```ini
addons_path = /mnt/modules/elite_vet,/mnt/modules/dalsi-projekt,/usr/lib/python3/dist-packages/odoo/addons
```

## Spuštění

```bash
git clone https://github.com/goatrental/elite_modules.git
cd elite_modules
docker compose up -d
```

Odoo běží na `http://localhost:8069`. Nasazení na existující server je
v [DOCKER.md](DOCKER.md).

## elite_vet — klinika Elite Vet

### `elite_vet_calendar` — Rozpis služeb

Aplikace **Rozpis služeb** a veřejná stránka `/rozpis-lekaru` s měsíčním
kalendářem. Aplikace má tři položky a nic víc.

**Rozpis** — jeden řádek má tři údaje:

| Pole | Hodnota |
|---|---|
| Datum | den služby |
| Lékařka | výběr ze seznamu |
| Směna | výběr z typů směn |

**Lékařky** — jméno a konec.

**Typy směn** — tady se mění čas i barva směny. Změna se hned promítne na web,
do vysvětlivek i do bublin u jmen.

| Název | Od | Do | Barva |
|---|---|---|---|
| Ranní služba | 8:00 | 14:00 | zelená |
| Odpolední služba | 14:00 | 20:00 | oranžová |
| Noční služba | 20:00 | 8:00 | fialová |
| Víkendová služba | 10:00 | 18:00 | růžová |
| Zavřeno *(celodenní poznámka)* | — | — | červená |

Typ se zaškrtnutou **Celodenní poznámkou** není služba lékařky — nezadává se u něj
lékařka ani čas a na webu se vypíše přes celou buňku. Stejně se dá založit
`Den otevřených dveří` nebo `Sanitární den`, každý ve své barvě.

Detaily v [elite_vet/elite_vet_calendar/README.md](elite_vet/elite_vet_calendar/README.md).

### `elite_vet_team` — Náš tým

Aplikace **Náš tým** a veřejná stránka `/nas-tym`. Klinika si sama spravuje lidi
včetně fotek, přeskládává je a zakládá sekce — do kódu se kvůli příchodu nebo
odchodu člověka nesahá.

| Položka | K čemu |
|---|---|
| Členové týmu | kanban s fotkami; přetažením se mění pořadí i sekce |
| Sekce | nadpisy na stránce; kotva do odkazu se dopočítá z názvu |
| Popisky podrobností | číselník pro Vzdělání, Praxe, Specializace… |

Fotka není povinná — bez ní se vykreslí kolečko s iniciálami, které se spočítají
ze jména (tituly se přeskakují). Kdo odejde, se nemusí mazat, stačí ho
archivovat.

Po instalaci je stránka naplněná tím, co na ní bylo předtím: 4 sekce, 8 lidí,
38 podrobností.

Detaily v [elite_vet/elite_vet_team/README.md](elite_vet/elite_vet_team/README.md).

### `elite_vet_reservation` — Rezervace

Aplikace **Rezervace** nahrazuje WinVet: ordinace, ordinační doba, rozpis
lékařů, úkony a rezervace jsou v Odoo a na `/rezervacni-system` běží vlastní
průvodce místo iframu. Recepce pracuje s Tabulí (sloupec na ordinaci) a frontou
žádostí z webu; stránka je česky, německy a rusky.

**Nasazení:** v produkčním `odoo.conf` za reverzní proxy musí být
`proxy_mode = True`, jinak by limit rezervací na IP adresu počítal adresu proxy
za všechny klienty dohromady.

Detaily v [elite_vet/elite_vet_reservation/README.md](elite_vet/elite_vet_reservation/README.md).


## elite_arena — herna Elite Arena

### `elite_arena_ggleap` — Herna (data z ggLeapu)

Odoo si každých 15 minut samo stáhne z ggLeapu hráče, návštěvy, prodeje,
produkty, počítače a rezervace (jen čtení, do ggLeapu nic nezapisuje). Hráči
s e‑mailem se propojí s kontakty a ty dostanou skupinu podle toho, jak chodí
(chodí pravidelně, přestává chodit, ztracený, přišel jen jednou…), takže jdou
rovnou filtrovat pro e‑mailing. Aplikace **Herna → Přehled** ukazuje tržby,
návštěvy, kdy se chodí a kdo odchází.

**Nastavení:** Herna → Konfigurace → Nastavení → vložit AuthToken z ggLeap
adminu (Settings → API → Public API) → *Uložit a otestovat spojení*.

Detaily v [elite_arena/elite_arena_ggleap/README.md](elite_arena/elite_arena_ggleap/README.md).


## elite_common — společné moduly

### `elite_pos_l10n_cs` — Čeština pokladny

Úplný český překlad `point_of_sale` a modulů `pos_*` pro Arenu, Trafiku i Vet. Na serveru je potřeba
přidat `/mnt/modules/elite_common` do `addons_path`.

Detaily v [elite_common/elite_pos_l10n_cs/README.md](elite_common/elite_pos_l10n_cs/README.md).

### `elite_pos_mobile` — Pokladna na mobilu

Kategorie se dají posouvat a na telefonu nezakryjí produkty. Detaily v
[elite_common/elite_pos_mobile/README.md](elite_common/elite_pos_mobile/README.md).


### `elite_pos_payment_color` — Barvy a rozložení plateb v pokladně

Platební metodě jde nastavit barvu tlačítka na obrazovce platby (písmo bílé nebo tmavé podle
čitelnosti) a v nastavení pokladny zvolit, zda se tlačítka plateb rozloží po celé výšce panelu,
nebo jsou seřazená za sebou. Instaluje se ručně. Detaily v
[elite_common/elite_pos_payment_color/README.md](elite_common/elite_pos_payment_color/README.md).

### `elite_pos_product_order` — Řazení produktů v pokladně

V nastavení pokladny „Oblíbené produkty první“ (produkty s hvězdičkou na začátku) a „Řazení
produktů“ podle názvu, nebo podle prodejnosti v dané pokladně za posledních N dní. Instaluje se
ručně. Detaily v [elite_common/elite_pos_product_order/README.md](elite_common/elite_pos_product_order/README.md).

### `elite_finance` — Výdaje a přehled příjmů

Společný základ pro Hernu a Trafiku: ruční výdaje s kategoriemi a doklady, součty z pokladny a přehled
příjmů a výdajů. Nainstaluje se sám s modulem pobočky. Detaily v
[elite_common/elite_finance/README.md](elite_common/elite_finance/README.md).

## elite_restaurace — restaurace IMI, Jack Grill Bar a Staroslovanská kuchyně Loket

Pokladny v režimu restaurace (sál, stoly), zboží z jídelních lístků, každá restaurace svůj sklad.
`elite_imi_pos` (IMI, pobočka Elite), `elite_jack_pos` (Jackgrillbar s.r.o.) a `elite_loket_pos`
(Přírodní Pivní Lázně s.r.o.) jsou datové moduly nad
společným `elite_common/elite_restaurant_pos`. Na serveru přidat `/mnt/modules/elite_restaurace`
do `addons_path`. Detaily v [elite_restaurace/README.md](elite_restaurace/README.md).

## elite_trafika — trafika Elite Trafika

### `elite_trafika_pos` — Pokladna trafiky

Pokladna pro pobočku Elite Trafika: 506 položek ve 35 skupinách převzatých
z Dotykačky, sklad, česká účetní osnova a DPH podle Dotykačky. Na serveru je potřeba
přidat `/mnt/modules/elite_trafika` do `addons_path`.

Detaily v [elite_trafika/elite_trafika_pos/README.md](elite_trafika/elite_trafika_pos/README.md).

### `elite_trafika_finance` — Příjmy a výdaje trafiky

Aplikace **Trafika**: přehled prodeje z pokladny, ručně zapsané výdaje a kolik zbývá. Detaily v
[elite_trafika/elite_trafika_finance/README.md](elite_trafika/elite_trafika_finance/README.md).

### `elite_trafika_dotykacka` — Historie z Dotykačky

Prodeje trafiky z Dotykačky (od 5. 2. 2026, 6 141 účtenek) jako uzavřené směny
a objednávky pokladny, aby byly ve výkazech pokladny; bez účetních zápisů a bez
pohybů skladu. Nastaví počáteční stav skladu podle Dotykačky. Instalovat až při
přechodu z Dotykačky na Odoo.

Detaily v [elite_trafika/elite_trafika_dotykacka/README.md](elite_trafika/elite_trafika_dotykacka/README.md).


dokumentace: 
https://claude.ai/artifact/Pc5MFy27S6h7AZC1Hgx9Ex

### `elite_trafika_dotykacka_update` — Novější prodeje z Dotykačky

Doplní prodeje z novějšího exportu Dotykačky (teď do 19. 11. 2026), jen doklady, které v Odoo ještě
nejsou; sklad nemění. Detaily v
[elite_trafika/elite_trafika_dotykacka_update/README.md](elite_trafika/elite_trafika_dotykacka_update/README.md).

## varyshop — značka Varyshop

### `varyshop_brand` — Logo Varyshop místo Odoo

V oficiálním Odoo 18 ukáže místo loga a názvu Odoo značku Varyshop: přihlášení, titulek okna,
favicona, ikona aplikace na mobilu, e-maily, pokladna, zákaznický displej, patička webu a portál.
Instaluje se jen tenhle modul, doplňky pro pokladnu, web a portál se přidají samy. Podrobnosti
v [varyshop/README.md](varyshop/README.md).

