# Rozcestník IMI & Jack

Stránka **/imi-jack** na elite-company.cz, kterou si host otevře z QR kódu u stolu. Dohodnuto s Coca-Colou.

- **Nahoře bannery**, které se samy střídají (šipky, tečky, na mobilu posun prstem; pod myší se zastaví).
- **Pod nimi karty IMI a Jack**, které vedou na imi-restaurant.cz a jackgrillbar.cz.
- **Mezi kartami medailon partnera** (Coca-Cola): logo a odkaz na stránku, kterou dodá Coca-Cola.
  Na počítači jsou karty vedle sebe, na mobilu pod sebou; medailon je vždy uprostřed mezi nimi.
- **V horní liště** tlačítka **Jídelní lístek IMI / JACK** (PDF lístky z webů restaurací, otevřou se v novém okně)
  a přepínač jazyků **CS · EN · DE · RU**, stejných jako na imi-restaurant.cz a jackgrillbar.cz.

## Jazyky

| Adresa | Jazyk |
|---|---|
| /imi-jack | podle jazyka prohlížeče: němčina, angličtina a ruština přesměrují na svou verzi, jinak čeština |
| /imi-jack/cs, /imi-jack/en, /imi-jack/de, /imi-jack/ru | daná verze |

Jazykové verze má stránka sama, takže web, na kterém běží (elite-company.cz), **nemusí mít tyto jazyky zapnuté**;
stačí, že jsou nainstalované v databázi (používají je weby IMI a Jack). Zdrojový jazyk textů je angličtina,
čeština, němčina a ruština jsou v `i18n/*.po`. Karty restaurací vedou na jazykovou verzi jejich webu
(`/`, `/en`, `/de`, `/ru`).

Texty a odkazy bannerů, karet i partnera mají verzi pro každý jazyk: v Odoo se přepíše ta, ve které je přihlášený
uživatel, ostatní se upraví ikonou jazyka u pole. Obrázky jsou pro všechny jazyky stejné.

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

Výchozí obsah (bannery Elite Arena a Elite Trafika, karty, texty ve čtyřech jazycích) je z odsouhlaseného návrhu a nahraje se jen při
instalaci; upgrade modulu změny z Odoo nepřepíše.

## Na kterém webu

Když databáze obsluhuje víc webů, nastavte v Nastavení → Technické → Systémové parametry
`elite_imi_jack_rozcestnik.website` = název webu (Web → Nastavení). Na ostatních webech pak /imi-jack vrátí 404.
Bez parametru je stránka na všech webech databáze.

## Nasazení

`elite_restaurace` už je v `addons_path`. Instalace:

```bash
docker compose exec odoo odoo -d odoo -i elite_imi_jack_rozcestnik --stop-after-init --no-http
# čeština, němčina a ruština se načtou samy, pokud jsou v databázi zapnuté; přidané později:
# Nastavení → Jazyky → Aktualizovat překlady
docker compose restart odoo
```

Testy: `--test-enable --test-tags /elite_imi_jack_rozcestnik`.
