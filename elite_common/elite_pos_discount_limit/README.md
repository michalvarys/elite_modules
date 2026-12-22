# Elite – předvolby slev a heslo (elite_pos_discount_limit)

Obsluha smí dát malou slevu sama, větší jen s heslem, které zná vedoucí. Nastavuje se zvlášť pro každou
pokladnu, stejně jako globální sleva.

## Nastavení (Prodejní místa → Konfigurace → Nastavení → Ceny)

Blok **Předvolby slev a heslo** je vidět, když je zapnutá globální sleva nebo sleva na položku.

- **Předvolby** – pilulky s procenty (výchozí 10, 15, 20, 25, 30, 40, 50, 70). Novou přidáte napsáním
  čísla, třeba `35`, a volbou „Vytvořit“. Křížkem ji z pokladny odeberete.
- **Bez hesla do (%)** – do této výše dá obsluha slevu sama (výchozí 10 %).
- **Maximum (%)** – vyšší slevu pokladna nedovolí ani s heslem (výchozí 70 %).
- **Heslo** – odemyká slevy nad hranicí bez hesla. Uloží se jen jeho otisk, ne heslo samotné.
  Prázdné pole při uložení ponechá současné heslo; zrušit ho jde zaškrtnutím **Zrušit heslo**.

Bez hesla se pokladna chová jako dřív: předvolby jsou vidět, ale slevy omezené nejsou.

## Na pokladně

**Globální sleva** (tlačítko Sleva): nad číselníkem jsou předvolby, u těch nad hranicí je zámek.
Klepnutí na předvolbu doplní číslo, jde ho ještě upravit, pak *Ok*.
- do hranice bez hesla se sleva hned použije,
- nad ní se pokladna zeptá na heslo (špatné heslo slevu nepovolí),
- nad maximem ukáže hlášku a slevu nedá.

**Sleva na položku** (% na číselníku): heslo se ptá jednou, jakmile napsané číslo přeskočí hranici
bez hesla; pro tu položku pak platí až do maxima. Kdo heslo nezadá, položka se vrátí na slevu,
kterou měla předtím.

Heslo se ověřuje přímo v pokladně, takže funguje i bez internetu. Po změně nastavení je potřeba
pokladnu znovu načíst.
