# Elite – fiskální platby a měsíční report pro účetní

Sdílený modul pro všechny pokladny. Odděluje fiskální platby od interních a z pokladny tiskne
měsíční report fiskálních plateb s rozpisem DPH pro účetní.

## Nastavení způsobu platby

**Pokladna → Konfigurace → Způsoby platby**, ve formuláři:

- **Fiskální (do reportu pro účetní)**: platby tímto způsobem jdou do měsíčního reportu. Ve výchozím
  stavu je zapnuté u všech způsobů kromě odložené platby (Pay Later).
- **Nefiskální alternativa**: způsob platby, který pokladna nabídne místo tohoto, když se na obrazovce
  platby vypne přepínač Fiskální. Musí mít vypnuté Fiskální a sám už alternativu mít nesmí. Do pokladen,
  které mají tento způsob, se přidá sám.

Příklad: ke způsobu „Kartou“ vytvořte „Kartou interní“ s vypnutým Fiskální a nastavte ho jako
nefiskální alternativu. Nefiskální hotovost potřebuje vlastní pokladní deník a v Odoo smí být jen
v jedné pokladně, stejně jako každá hotovost.

Způsob platby nejde měnit, dokud je otevřená směna pokladny, která ho používá (pravidlo Odoo). Nastavte
ho tedy při zavřené pokladně.

### S modulem EET

Je-li nainstalovaný `elite_eet_pos`, nainstaluje se sám i `elite_eet_pos_fiscal_report`. Způsob platby
se zapnutým **Evidovat v EET** má pak vždy zapnuté Fiskální a nejde ho vypnout, aby report seděl
s evidencí v EET. Nefiskální alternativa proto musí mít vypnuté i Evidovat v EET.

Od spuštění EET na pokladně je fiskální část objednávky **přesně její tržba v EET**. Objednávka bez
tržby v EET (zaplacená nefiskálně nebo způsobem, který se v EET neeviduje) ve fiskálním reportu ani
ve fiskální uzávěrce není.

## Přepínač na obrazovce platby

Má-li některý způsob platby pokladny nefiskální alternativu, je nad způsoby platby přepínač Fiskální (bez popisku).

- **Zapnutý** (výchozí u každé nové objednávky): pokladna nabízí všechny způsoby platby kromě
  nefiskálních alternativ.
- **Vypnutý**: nabízí nefiskální alternativy a ostatní nefiskální způsoby
  platby, které nejsou alternativou (např. účet zákazníka) – ty se nabízejí v obou režimech.
  Nabízí i fiskální způsoby platby, které na pokladně nefiskální alternativu nemají (např. jediný
  platební terminál). Platba jimi je vždy fiskální a jde do EET, i když je přepínač vypnutý.

Už zadané platby se při přepnutí převedou na protějšek (Kartou ↔ Kartou interní). Platby odeslané
do platebního terminálu zůstávají, jak jsou.

Vpravo dole na obrazovce platby je poměr fiskálních a nefiskálních plateb zaplacených účtenek
otevřené směny v procentech, např. „82 % / 18 %“ (fiskální / nefiskální). Po podržení myši ukáže
i částky. Načte se při každém otevření obrazovky platby; dokud se v směně nic nezaplatilo, není vidět.

## Zavírání pokladny

Okno **Zavřít pokladnu** ukazuje fiskální způsob platby a jeho nefiskální alternativu jako jeden
řádek (s názvem fiskálního), např. Kartou = Kartou + Kartou interní. U hotovosti počítá s hotovostí
fiskální i nefiskální, protože je v jedné kase: obsluha napočítá celou kasu. Nefiskální hotovost se
zaúčtuje do svého deníku tak, jak byla zaplacena, a případný rozdíl při počítání jde na fiskální
hotovost. Uzávěrku jen s fiskálními platbami tiskne položka menu Uzávěrka (modul
`elite_pos_fiscal_closing_receipt`).

## Měsíční report pro účetní

V menu pokladny (☰) je **Měsíční report pro účetní**. Vyberte měsíc (předvybraný je minulý) a vytiskněte
ho na účtenkovou tiskárnu; bez tiskárny se otevře tisk prohlížeče.

**Z backendu:** **Pokladna → Reporty → Měsíční report pro účetní** (vedoucí pokladny). Vyberte firmu
(jen u více firem), měsíc a rok; předvybraný je minulý měsíc. Stáhne se PDF „Report prodejů RRRR-MM“.

PDF má vzhled podle nastavení dokumentů firmy (Nastavení → Vzhled dokumentů: rozvržení, logo, údaje firmy,
písmo, formát papíru). Pod patičkou firmy je na každé stránce logo Varyshop
a řádek „Prodejní systém Varyshop POS - varyshop.cz/pos - info@varyshop.cz -
Varyshop LLC - B20250061914“. Údaje firmy (adresa, IČO, DIČ) jsou v hlavičce rozvržení; když se hlavička
nevejde do horního okraje formátu papíru, zmenšete logo nebo zvětšete horní okraj.

**Pobočka bez IČO:** když firma pokladny nemá vyplněné IČO a je pobočkou jiné firmy, report (PDF i účtenka)
uvede údaje nejbližší mateřské firmy s IČO (název, adresa, IČO, DIČ, u PDF i její vzhled dokumentů) a pod
ně „Provozovna: název a adresa pobočky“. Pobočka s vlastním IČO je na reportu sama za sebe.

**Kompletní report** (zaškrtávátko v backendu i v pokladně): pod souhrn přidá dny měsíce, ve kterých se
prodávalo (dny bez prodeje vynechá), s počtem účtenek. Každý den je rozepsaný podle způsobu platby
(Hotově, Kartou…): u každého sazby DPH (bez daně, daň, s daní) a „Celkem <způsob platby>“, pod tím
„Celkem <den>“. Účtenka zaplacená více způsoby se do každého počítá podílem jeho plateb. V PDF se den
nerozdělí na dvě stránky.

Na reportu je:

- nadpis „Report prodejů – měsíc rok“, firma, IČO, DIČ,
- **rozpis DPH podle sazeb**: bez daně, daň, s daní,
- **celkem**: bez daně, daň, zaokrouhlení (jen když nějaké je), celkem s daní a počet účtenek,
- fiskální platby podle způsobu platby a podle pokladny,
- u kompletního reportu rozpis po dnech a způsobech platby.

Jak se počítá:

- **Celá firma pokladny**: všechny její pokladny, objednávky zaplacené v daném kalendářním měsíci
  (čas Europe/Prague, případně podle časového pásma uživatele).
- **Jen platby fiskálními způsoby.** Objednávka zaplacená zčásti nefiskálně se započítá poměrem:
  DPH jejích položek se vynásobí podílem fiskálních plateb na celé platbě.
- **Vratky** jsou záporné objednávky a snižují měsíc, ve kterém se vrátilo. Fiskální jsou podle vrácené
  objednávky, ne podle způsobu, jakým se peníze vracejí: vratka nefiskální objednávky není fiskální nikdy,
  vratka fiskální objednávky vždy (jde na fiskální způsob platby vrácené objednávky).
- **Zaokrouhlení** je rozdíl mezi fiskálními platbami a součtem rozpisu DPH (zaokrouhlení hotovosti).
  Celkem s daní je tak vždy součet fiskálních plateb.

Data vrací `pos.config.get_elite_fiscal_report(year, month, daily)`; počítá s právy superuživatele po ověření
přístupu k pokladně, takže report vytiskne i pokladní.

## Nasazení

```bash
odoo -d <databáze> -i elite_pos_fiscal_report --stop-after-init
```

Pak u způsobů platby nastavit Fiskální a nefiskální alternativy (při zavřených pokladnách).
