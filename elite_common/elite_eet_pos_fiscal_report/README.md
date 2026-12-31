# Elite – EET a fiskální platby

Propojení `elite_eet_pos` a `elite_pos_fiscal_report`; instaluje se samo, když jsou oba moduly.

- Způsob platby se zapnutým **Evidovat v EET** má vždy zapnuté **Fiskální**. Ve formuláři ho nejde
  vypnout a zapnutím EET se zapne samo. Měsíční report pro účetní tak obsahuje všechno, co šlo do EET.
- Při instalaci se Fiskální zapne u všech způsobů platby evidovaných v EET.
- Nově zakládaná nefiskální alternativa (z pole Nefiskální alternativa) má vypnuté Fiskální i EET.
- Od spuštění EET na pokladně je fiskální část objednávky přesně její tržba v EET (report pro účetní,
  fiskální uzávěrka i poměr na pokladně). Co nešlo do EET, fiskálně nikde není.
