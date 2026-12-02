# Elite – fiskální uzávěrka pokladny

Propojení modulů `elite_pos_closing_receipt` (tištěná uzávěrka) a `elite_pos_fiscal_report`
(fiskální a nefiskální platby). Instaluje se samo, když jsou oba moduly.

## Uzávěrka jen s fiskálními platbami

V menu pokladny (☰) je položka **Uzávěrka**. Otevře náhled uzávěrky otevřené směny jen s fiskálními
platbami a tlačítko **Vytisknout** (na účtenkovou tiskárnu, bez ní přes tisk prohlížeče). Na uzávěrce je
pod nadpisem „Fiskální platby“.

- **Tržba, platby, počet účtenek**: jen platby fiskálními způsoby platby.
- **Hotovost v kase**: počáteční stav, fiskální hotovost a vklady/výběry.
- **DPH a prodej podle kategorií**: účtenka zaplacená zčásti nefiskálně se počítá podílem fiskálních
  plateb, stejně jako v měsíčním reportu pro účetní.
- Slevy a vratky se samostatně nevypisují (vratky jsou záporné položky v kategoriích).

## Uzávěrka při zavírání pokladny

Uzávěrka tištěná z okna zavírání pokladny sčítá fiskální způsob platby s jeho nefiskální alternativou
do jednoho řádku a hotovost v kase ukazuje fiskální i nefiskální, stejně jako okno zavírání
(viz README modulu `elite_pos_fiscal_report`).
