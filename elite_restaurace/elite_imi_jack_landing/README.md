# Rozcestník IMI & Jack

Stránka **/imi-jack** na elite-company.cz, kterou si host otevře z QR kódu u stolu. Dohodnuto s Coca-Colou.

- **Nahoře bannery**, které se samy střídají (šipky, tečky, na mobilu posun prstem; pod myší se zastaví).
- **Pod nimi karty IMI a Jack**, které vedou na imi-restaurant.cz a jackgrillbar.cz.
- **Mezi kartami medailon partnera** (Coca-Cola): logo a odkaz na stránku, kterou dodá Coca-Cola.
  Na počítači jsou karty vedle sebe, na mobilu pod sebou; medailon je vždy uprostřed mezi nimi.
- **V horní liště** tlačítka **IMI** a **JACK** s ikonou příboru (PDF lístky z webů restaurací, otevřou se v novém okně)
  a přepínač jazyků **CS · EN · DE · RU**, stejných jako na imi-restaurant.cz a jackgrillbar.cz.

## Jazyky

Standardní jazyky webu Odoo, stejně jako na imi-restaurant.cz a jackgrillbar.cz:

| Adresa | Jazyk |
|---|---|
| /imi-jack | čeština (výchozí jazyk webu) |
| /en/imi-jack, /de/imi-jack, /ru/imi-jack | angličtina, němčina, ruština |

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

Databáze obsluhuje víc webů (elite-company.cz, IMI, Jack). Web stránky se vybírá v **Web → Rozcestník IMI & Jack →
Partner a stránka → Web**; na ostatních webech /imi-jack vrátí 404 a není v jejich sitemap. Instalace ho nastaví sama
na web s doménou elite-company.cz (pokud v databázi je). Prázdné pole = stránka je na všech webech.

## Nasazení

`elite_restaurace` už je v `addons_path`. Instalace:

```bash
docker compose exec odoo odoo -d odoo -i elite_imi_jack_landing --stop-after-init --no-http
docker compose restart odoo
```

Pak na webu, kde stránka běží (elite-company.cz), přidat jazyky: **Web → Nastavení → Jazyky webu**:
angličtina, němčina, ruština (výchozí zůstane čeština). V databázi už jsou zapnuté kvůli webům IMI a Jack, takže se
jejich překlady načtou při instalaci. Pozor: jazyky platí pro celý web, ostatní stránky elite-company.cz pak půjdou
otevřít i na /en/…, /de/…, /ru/… (nepřeložené texty zůstanou česky).

Testy: `--test-enable --test-tags /elite_imi_jack_landing`.
