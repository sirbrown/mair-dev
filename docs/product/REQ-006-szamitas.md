# REQ-006 – számítási előkészítés, nem implementáció

Forrás: 3c08e98, docs/bev_j04/ (2023_BEVJ04.xml, ÁNYK és ONYA útmutatók), [NAV BEV_J04 útmutató](https://nav.gov.hu/pfile/file?path=%2Fnyomtatvanyok%2Fletoltesek%2Fnyomtatvanykitolto_programok%2Fnyomtatvanykitolto_programok_nav%2Fbev_j04%2Fbev_j04#page=24).

- A 2023-as XML első 0D sorában a B mennyiség × C adómérték (90,487 Ft/l) egész forintra kerekítve egyezett D-vel. A helyi ellenőrzés pontos decimális számítással történt. Ez egy sor ellenőrzése, nem a teljes bevallás igazolása. Éles adatot ne másoljunk tesztbe.
- Szintetikus próba: 1000 liter × 90,487 = 90 487 Ft. A sorösszeg és az ezer forintos összesítő kerekítését külön teszteljük. A mérték nem állandó: a specifikáció szerint a számla keltéhez tartozó időszak táblázatát kell kiválasztani.
- Vegyes számlán csak a kijelölt tételek számítanak. A G/B/K/Z kód számlaszintű, alapértéke G. Később a bevallási állapotot az újraimport miatti tételcserétől függetlenül kell reprodukálni.
- Az ONYA útmutató hónapszámra vonatkozó példáit és a havi első használó szabályát is ellenőrizni kell. Az időarányos alapot, művelési ág szerinti szorzót, mennyiségi korlátot és korábbi igényléseket külön kell tesztelni. A 2023-as mezőazonosítók nem tekinthetők automatikusan érvényesnek az új nyomtatványon.
