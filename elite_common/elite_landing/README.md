# Rozcestníky Elite

Rozcestník je domovská stránka (/) vlastního webu Odoo: nahoře se střídají bannery, pod nimi jsou karty, které vedou
dál. Modul zakládá dva weby:

| Web | Doména | Karty | Partner |
|---|---|---|---|
| **Elite** | www.elite-company.cz | IMI & Jack, Elite Arena, Elite Trafika, Elite Vet | – |
| **IMI & Jack** | imi-jack.elite-company.cz | IMI, Jack (+ tlačítka jídelních lístků v liště) | Coca-Cola |

Rozcestník IMI & Jack je dohodnutý s Coca-Colou a host si ho otevře z QR kódu u stolu. Stará adresa
`/imi-jack` vede na web IMI & Jack (301) z jakéhokoli webu databáze, takže vytištěné QR kódy na
elite-company.cz/imi-jack fungují dál.

- **Bannery** se samy střídají (šipky, tečky, na mobilu posun prstem; pod myší se zastaví). Jeden banner může být
  na více rozcestnících; teď jsou Elite Arena, Elite Trafika a Elite Vet na obou.
- **Karty** vedou na weby firem nebo restaurací. Na počítači jsou vedle sebe (až čtyři v řadě), na mobilu pod sebou.
  Karta bez fotky má barvu pozadí a jemnou záři v barvě firmy; když logo obsahuje název, jde název vypnout.
  Rozcestník Elite má všechny karty v jednom stylu: bez fotky a loga, jen záře v barvě firmy a texty.
- **Medailon partnera** (logo a odkaz, který dodá partner) je uprostřed mezi dvěma kartami.
- **V horní liště** tlačítka jídelních lístků (karty s vyplněným odkazem na lístek, otevřou PDF v novém okně)
  a přepínač jazyků **CS · EN · DE · RU**.

## Jazyky

Standardní jazyky webu Odoo. Oba weby mají češtinu (výchozí), angličtinu, němčinu a ruštinu; ostatní weby databáze
(Elite Trafika, IMI, Jack…) mají svoje jazyky jako dosud.

| Adresa | Jazyk |
|---|---|
| / | čeština |
| /en, /de, /ru | angličtina, němčina, ruština |

Při první návštěvě Odoo vybere jazyk podle prohlížeče, pak si volbu pamatuje (cookie `frontend_lang`).
Přepínač v liště je běžný přepínač jazyků Odoo (`js_change_lang`), jen jinak vypadá.

Zdrojový jazyk textů je angličtina, čeština, němčina a ruština jsou v `i18n/*.po`. Karty vedou na jazykovou verzi
cílového webu (`/`, `/en`, `/de`, `/ru`); Elite Trafika má jen češtinu, její karta vede vždy na úvodní stránku.
Texty a odkazy mají verzi pro každý jazyk: v Odoo se přepíše ta, ve které je přihlášený uživatel, ostatní se upraví
ikonou jazyka u pole. Obrázky jsou pro všechny jazyky stejné.

## Jak obsah měnit

Web → Konfigurace → **Rozcestníky** (vidí správce webu, skupina *Website / Restricted Editor*):

| Menu | Co tam je |
|---|---|
| Rozcestníky | Jeden rozcestník na web: nadpis v záhlaví, titulek a popis pro vyhledávače, patička, rychlost střídání bannerů. Záložky **Karty** (pořadí přetažením, fotka, logo, odkazy, odkaz na jídelní lístek, barvy), **Bannery** a **Partner**. Tlačítko **Otevřít rozcestník** ho otevře na doméně webu. |
| Bannery | Všechny bannery; u každého, na kterých rozcestnících se ukazuje. Hotový banner (třeba od Coca-Coly) stačí nahrát jako **Obrázek** (2480 × 680 px) a texty nechat prázdné; pro mobil jde přidat **Obrázek na mobil** (800 × 860 px). |

Barvy se zadávají ve tvaru `#RRGGBB`, odkazy musí začínat `https://` (nebo `/` pro stránku tohoto webu).
Odkaz partnera se otevírá v novém okně a má `rel="sponsored"`.

Výchozí obsah (weby, bannery, karty, texty ve čtyřech jazycích) se nahraje jen při instalaci; upgrade modulu
změny z Odoo nepřepíše. Nový rozcestník pro další web stačí založit v menu Rozcestníky.

## Nasazení

`elite_common` už je v `addons_path`. Před instalací:

1. **Web Elite Trafika** (web 4) dnes odpovídá i na www.elite-company.cz. V Web → Konfigurace → Weby zkontrolujte jeho
   doménu: musí být `https://www.elite-trafika.cz`. Domény webů jsou v Odoo unikátní; když má Trafika ještě
   www.elite-company.cz, instalace web Elite založí bez domény (varování v logu) a doménu je pak potřeba přepsat ručně.
2. **DNS a proxy** pro `imi-jack.elite-company.cz`: záznam (A nebo CNAME) na server s Odoo, host v reverse proxy,
   certifikát. Pokud má Odoo `dbfilter` podle domény, musí subdoména vybrat stejnou databázi jako elite-company.cz.
3. Pokud proxy nepřesměrovává `elite-company.cz` bez www na `www.elite-company.cz`, doplňte to: Odoo vybírá web podle
   přesného hostu a bez www by se ukázal výchozí web.

Instalace:

```bash
docker compose exec odoo odoo -d odoo -i elite_landing --stop-after-init --no-http
docker compose restart odoo
```

Jiné domény stačí přepsat u webů Elite a IMI & Jack, modul je při upgradu nepřepíše.

Testy: `--test-enable --test-tags /elite_landing`.
