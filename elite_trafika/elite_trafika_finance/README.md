# Trafika – příjmy a výdaje

Odoo 18 modul. Přidá aplikaci **Trafika** s přehledem prodeje z pokladny Elite Trafika a ručně zapsaných
výdajů. Výpočet a pravidla výdajů jsou v [README modulu elite_finance](../../elite_common/elite_finance/README.md).

## Instalace

V `addons_path` musí být `elite_common` a `elite_trafika`.

```bash
docker compose exec odoo odoo -d NAZEV_DATABAZE -i elite_trafika_finance --stop-after-init --no-http
docker compose restart odoo
```

Při instalaci se vybere firma *Elite Trafika* a všechny její pokladny. Změna je v Trafika → Konfigurace →
Pokladny a příjmy (jen správce systému).

Přístup dává skupina **Trafika: Příjmy a výdaje**. Správce ji dostane při instalaci, ostatním ji přidejte
v Nastavení → Uživatelé.

## Přehled

Přepínač nahoře ukáže *Příjmy a výdaje*, *Jen prodej*, nebo *Jen výdaje*. Pod ním je věta o období, karty se
srovnáním, graf v čase, výdaje podle kategorií, největší výdaje, nejprodávanější zboží, skupiny zboží
a způsoby platby. Kliknutí na kartu nebo řádek otevře záznamy.

Prodeje z Dotykačky (modul `elite_trafika_dotykacka`) jsou v pokladně, takže je přehled započítá také.
