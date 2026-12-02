# Elite – fiskální uzávěrka pokladny

Propojení modulů `elite_pos_closing_receipt` (tištěná uzávěrka) a `elite_pos_fiscal_report`
(fiskální a nefiskální platby). Instaluje se samo, když jsou oba moduly.

## Uzávěrka jen s fiskálními platbami

V menu pokladny (☰) je položka **Uzávěrka**. Otevře náhled uzávěrky otevřené směny jen s fiskálními
platbami a tlačítko **Vytisknout** (na účtenkovou tiskárnu, bez ní přes tisk prohlížeče). Účtenka vypadá
stejně jako běžná uzávěrka, jen s fiskálními částkami.

- **Tržba, platby, počet účtenek**: jen platby fiskálními způsoby platby.
- **Hotovost v kase**: počáteční stav, fiskální hotovost a vklady/výběry.
- **DPH a prodej podle kategorií**: účtenka zaplacená zčásti nefiskálně se počítá podílem fiskálních
  plateb, stejně jako v měsíčním reportu pro účetní.
- Slevy a vratky se samostatně nevypisují (vratky jsou záporné položky v kategoriích).

### Tisk z backendu

Fiskální uzávěrku kterékoli směny (i uzavřené) jde vytisknout z formuláře směny (Prodejní místa →
Výkazy → Směny): tlačítko **Vytisknout fiskální uzávěrku** vedle „Vytisknout uzávěrku“, nebo v seznamu
směn menu **Tisk → Fiskální uzávěrka pokladny**. Tiskne se přes tisk prohlížeče, stejně jako uzávěrka
se všemi platbami. U uzavřené směny se neukazuje spočítaná hotovost ani rozdíl, protože se počítá
za fiskální i nefiskální hotovost dohromady.

## Uzávěrka při zavírání pokladny

Uzávěrka tištěná z okna zavírání pokladny sčítá fiskální způsob platby s jeho nefiskální alternativou
do jednoho řádku a hotovost v kase ukazuje fiskální i nefiskální, stejně jako okno zavírání
(viz README modulu `elite_pos_fiscal_report`).
