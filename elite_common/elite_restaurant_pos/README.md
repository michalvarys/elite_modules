# Elite – restaurační pokladna (základ)

Společný kód restauračních pokladen. Restaurace jsou datové moduly ve složce `elite_restaurace/`
(`elite_imi_pos`, `elite_jack_pos`, další např. Loket), každý obsahuje:

- `skupiny.csv` – skupiny pokladny (hlavní skupina a podskupiny),
- `zbozi.csv` – lístek: `kod`, `skupina`, `nazev`, `cena` (s DPH), `dph`, `sklad`, `alergeny`,
- `data/setup.xml` – firma, mateřská firma, název pokladny, zkratka skladu, sál a počet stolů,
  nebo `'floors': True` pro patra podle `floors.json`.
- `floors.json` (volitelně) – patra, sekce s barvou a názvem, popisky a stoly (číslo, poloha
  a velikost v pixelech, počet míst). Pozadí pater `static/img/floor_<key>.png` nakreslí
  `scripts/gen_floors.py <složka modulu>` (Pillow). Patro se založí jednou; patro přidané do
  `floors.json` později se při `-u` založí a přidá k pokladně.
  - `prefix` u patra = **označení stolů** (pole „Označení stolů“ na patře v Odoo). Pokladna ho
    píše před číslo stolu všude, kde stůl jmenuje: v horní liště, na bonech do kuchyně, na účtence
    i v seznamu objednávek („IMI 1“, „JACK 1“, „ZAHRADA 21“). Modul ho nastaví, jen když patro žádné
    označení nemá; v Odoo jde změnit.
  - `shared` u patra = společné patro více restaurací v jedné budově (Zahrada IMI a Jacku). Založí
    ho první restaurace; vlastní kopii, kterou restaurace měla dřív, z pokladny vyřadí a archivuje
    (s otevřenými objednávkami na jejích stolech počká).
  - `linked_floors` = xml id pater druhé restaurace v budově; pokladny si je nabízejí navzájem.
  - Patra pokladně modul dává jednou (patro, které obsluha z pokladny odebere, už nevrací).
    S otevřenou směnou Odoo patra pokladny měnit nedovolí: změna proběhne při `-u` se zavřenou
    pokladnou (v logu je varování „floors will change“).

`data/*_data.xml` se generuje ze CSV:

```bash
python3 elite_common/elite_restaurant_pos/scripts/gen_data.py elite_restaurace/elite_imi_pos "IMI Restaurant"
```

## Co nastavení udělá

| Oblast | Nastavení |
|---|---|
| Firma | najde firmu podle názvu, jinak ji založí (jako pobočku, když je zadaná mateřská firma); přístup dostane admin |
| Účetnictví | česká osnova a ceny včetně DPH, jen pokud firma ještě účetnictví nemá |
| DPH | `jidlo` 12 %, `mleko` (mléko a mléčné nápoje = „vybrané nápoje“) 12 % na místě i s sebou, `alkohol` a `ostatni` (např. IQOS) 21 %, `nealko` (nápoje na místě) 21 % do 31. 12. 2026, od 1. 1. 2027 12 % (zákon č. 180/2026 Sb.) |
| Sklad | vlastní sklad restaurace (zkratka z `setup.xml`); `sklad = ano` mají lahve a plechovky, ostatní se neskladují |
| Pokladna | režim restaurace: sál se stoly, tisk účtu před platbou, dělení účtu, platby Hotově a Kartou |

Sazby DPH zboží se nastaví při instalaci i při každé aktualizaci modulu podle `zbozi.csv`.
Pokladnu, která se ještě nepoužívá, lze přepnout dřív (třeba kvůli testu před otevřením): systémový parametr
`elite_restaurant_pos.soft_drink_reduced_from` = den ve tvaru `2026-12-30`, pak aktualizace modulu nebo spuštění
naplánované akce. Pozdější den než 1. 1. 2027 se nepoužije. Parametr platí pro všechny restaurace v databázi.

Přechod nealka na 12 % udělá naplánovaná akce „Restaurace: DPH nealko 12 % od 1. 1. 2027“
(1. 1. 2027 v 0:01, pak se sama vypne). Nealko dostane vlastní daň „12 % nealko na místě“ (kopie
12% daně se stejnými řádky DPH přiznání), aby ho šlo odlišit od jídla.

**S sebou a rozvoz** (dodání zboží, ne stravovací služba – Informace GFŘ ke změnám DPH od 1. 1. 2027):
každá restaurační pokladna má zapnuté „s sebou“ s daňovou pozicí „Prodej s sebou“, která mění jen
„12 % nealko na místě“ na 21 %. Jídlo zůstává 12 %, alkohol 21 %, prodejní cena se nemění (mění se jen
rozpad DPH). Pozice se zkontroluje při každé aktualizaci modulu. Rozvoz přes Jídlo pod nos jde mimo
tyto pokladny.

Pokladna otevřená přes půlnoc 31. 12. drží daně z doby načtení: po 0:01 ji obnovte.

Pokladnu, sál a stoly modul zakládá jen jednou; další úpravy (rozmístění stolů, tiskárny do kuchyně
a baru) se dělají v Odoo a aktualizace je nepřepíše. Aktualizace zboží a skupin jen doplní nové řádky
z CSV, už nahrané nepřepíše.

Nové hlavní skupiny a předvolené poznámky (`notes` v `setup.xml`) přidá aktualizace i do už založené
pokladny, každou jen jednou – co obsluha z pokladny odebere, zůstane odebrané. Nová skupina se přidá
i do pokladny s otevřenou směnou (jako u nové skupiny v Odoo); obsluha ji uvidí po znovunačtení pokladny.

Poznámky jsou v Odoo společné pro všechny pokladny a pokladna je ukazuje podle pořadí (pole Pořadí).
Pokladna se seznamem `notes` ukazuje jen ty své (bez něj všechny). Chybějící poznámka se založí
s pořadím hned vedle poznámek seznamu, které už existují, takže každá pokladna má poznámky v pořadí
svého seznamu a pořadí poznámek ostatních pokladen se nemění.

`till` v `setup.xml` jsou další hodnoty nově zakládané pokladny (např. `product_order`); u už
založené pokladny je modul nemění.

## Tlačítka u číselníku a účet

Na restaurační pokladně je u číselníku místo „Zákazník“ tlačítko **Účtenka** (tisk účtenky před zaplacením,
když je v nastavení pokladny zapnutý tisk účtu). „Zákazník“ je první v nabídce **Akce** a tlačítko
poznámky pro kuchyň se jmenuje krátce **Poznámka**.

Účtenka píše v hlavičce „Stůl JACK 5, hosté: 4“. Ve Varyshop image dřív stálo „Tabulka“, protože slovo
„Table“ překládá i textový editor Odoo a jeho překlad vyhrál. Úprava funguje ve Varyshop image
i v oficiálním Odoo 18.

## S sebou / na místě

Na hlavní liště restaurační pokladny (vedle tlačítka Chod) je přepínač, který ukazuje, jak je objednávka
vedená: **Na místě**, nebo **S sebou** (oranžově). Klepnutím se přepne; v Akcích zůstává jen na malých
displejích. Způsob platby se zaškrtnutým **Vždy s sebou** (Pokladna → Konfigurace → Způsoby platby, např.
Jídlo pod nos) přepne objednávku na s sebou sám, když ji obsluha nepřepnula; částka zůstává, mění se jen DPH
nealka. Zaškrtnout jde i při otevřené směně, pokladna to uvidí po obnovení.
