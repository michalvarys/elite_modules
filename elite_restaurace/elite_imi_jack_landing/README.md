# Rozcestník IMI & Jack

Vlastní web **IMI & Jack** na **imi-jack.elite-company.cz**: host si ho otevře z QR kódu u stolu a hned vidí rozcestník.
Dohodnuto s Coca-Colou. Stará adresa elite-company.cz/imi-jack přesměruje (301) sem.

- **Nahoře bannery**, které se samy střídají (šipky, tečky, na mobilu posun prstem; pod myší se zastaví).
- **Pod nimi karty IMI a Jack**, které vedou na imi-restaurant.cz a jackgrillbar.cz.
- **Mezi kartami medailon partnera** (Coca-Cola): logo a odkaz na stránku, kterou dodá Coca-Cola.
  Na počítači jsou karty vedle sebe, na mobilu pod sebou; medailon je vždy uprostřed mezi nimi.
- **V horní liště** tlačítka **IMI** a **JACK** s ikonou příboru (PDF lístky z webů restaurací, otevřou se v novém okně)
  a přepínač jazyků **CS · EN · DE · RU**, stejných jako na imi-restaurant.cz a jackgrillbar.cz.

## Jazyky

Standardní jazyky webu Odoo, stejně jako na imi-restaurant.cz a jackgrillbar.cz. Web IMI & Jack má zapnuté jen
svoje jazyky, elite-company.cz zůstává česky.

| Adresa na imi-jack.elite-company.cz | Jazyk |
|---|---|
| / (stejné jako /imi-jack) | čeština (výchozí jazyk webu) |
| /en, /de, /ru | angličtina, němčina, ruština |

Při první návštěvě Odoo vybere jazyk podle prohlížeče, pak si volbu pamatuje (cookie `frontend_lang`).
Přepínač v liště je běžný přepínač jazyků Odoo (`js_change_lang`), jen jinak vypadá.

Zdrojový jazyk textů je angličtina, čeština, němčina a ruština jsou v `i18n/*.po`. Karty restaurací vedou na
jazykovou verzi jejich webu (`/`, `/en`, `/de`, `/ru`). Texty a odkazy bannerů, karet i partnera mají verzi pro
každý jazyk: v Odoo se přepíše ta, ve které je přihlášený uživatel, ostatní se upraví ikonou jazyka u pole.
Obrázky jsou pro všechny jazyky stejné.

## Jak obsah měnit

Web → Rozcestník IMI & Jack (vidí správce webu, skupina *Website / Restricted Editor*):

| Menu | Co tam je |
|---|---|
| Bannery | Seznam bannerů; pořadí přetažením, vypnutím přepínače banner zmizí. Hotový banner (třeba od Coca-Coly) stačí nahrát jako **Obrázek** (2480 × 680 px) a texty nechat prázdné; pro mobil jde přidat **Obrázek na mobil** (800 × 860 px). |
| Partner a stránka | Logo partnera (PNG s průhledným pozadím), odkaz, název, barvy medailonu; text záhlaví a patičky, rychlost střídání bannerů. Bez odkazu logo nejde rozkliknout; bez loga se ukáže název. |
| Restaurace | Karty IMI a Jack: fotka, logo, otevírací doba, odkaz, **odkaz na jídelní lístek** (PDF; prázdný = tlačítko v liště zmizí), barvy. |
| Otevřít rozcestník | Otevře /imi-jack v novém okně. |

Barvy se zadávají ve tvaru `#RRGGBB`, odkazy musí začínat `https://` (nebo `/` pro stránku tohoto webu).
Odkaz partnera se otevírá v novém okně a má `rel="sponsored"`.

Výchozí obsah (bannery Elite Arena, Elite Trafika a Elite Vet, karty, texty ve čtyřech jazycích) je z odsouhlaseného návrhu a nahraje se jen při
instalaci; upgrade modulu změny z Odoo nepřepíše.

## Na kterém webu

Instalace vytvoří web **IMI & Jack** (Web → Konfigurace → Weby): doména `https://imi-jack.elite-company.cz`,
domovská stránka `/imi-jack`, jazyky čeština (výchozí), angličtina, němčina, ruština. Rozcestník mu patří
(**Web → Rozcestník IMI & Jack → Partner a stránka → Web**). Na ostatních webech databáze /imi-jack přesměruje na
doménu tohoto webu; web bez domény vrátí 404. Prázdné pole Web = stránka je na všech webech.

## Nasazení

`elite_restaurace` už je v `addons_path`. Instalace:

```bash
docker compose exec odoo odoo -d odoo -i elite_imi_jack_landing --stop-after-init --no-http
docker compose restart odoo
```

Mimo Odoo je potřeba subdoménu nasměrovat na stejný server jako elite-company.cz:

1. DNS: záznam `imi-jack.elite-company.cz` (A nebo CNAME) na server s Odoo.
2. Reverse proxy: přidat host `imi-jack.elite-company.cz` k Odoo a vydat pro něj certifikát.
3. Pokud má Odoo `dbfilter` podle domény, musí subdoména vybrat stejnou databázi jako elite-company.cz.

Jinou doménu stačí přepsat u webu IMI & Jack, modul ji při upgradu nepřepíše.

Testy: `--test-enable --test-tags /elite_imi_jack_landing`.
