# MAIR-003 – Önkiszolgáló User-regisztráció

- **Állapot / változat:** Ready / v1.0 · 2026-12-30 · első kör, 0.1.1-dev
- **Projekt / döntéshozó:** MAIR, dev/mair-round1 · terméktulajdonos
- **Forrás:** tulajdonosi megbízás; a kód alapja 697d3d23a35a850f1550076cdfc193cb925087c9, előzmény: [MAIR-002](../tasks/MAIR-002.md). A munkapéldány követelményfájlja eltér, nem azt kell alapul venni és nem kell felülírni.
- **Irányadó összevetés:** git diff f9a735085ea7a8ff723469b07d0109c7c346b06a b8a1cfd18b11de3412105d7684c573ea0d558bcb -- docs/product/requirements.md (4 hozzáadott, 9 törölt sor). A második commit fájlja a célszöveg.

## Probléma és változáshatás

Ma az Admin indítja a meghívást, sikeres beváltás után újra be kell lépni. A telepítés után a Vendég önállóan is tudjon User fiókot létrehozni, és a jelszó mentése után azonnal a saját főoldalán legyen.

| Forrás | Besorolás | Hatás, döntés |
| --- | --- | --- |
| REQ-002-03 | Új jogosultsági kivétel | A belépésből induló regisztráció és befejezése nyilvános, más belső út nem nyílik meg. Az első Admin külön telepítési kapuja elsőbbséget élvez. |
| REQ-001-07 | Pontosítás és viselkedésváltozás | A kérelem még nem fiók. Első jelszó mentésekor fiók és automatikus belépés mindkét User-útvonalon. Felülírja a MAIR-002 belépőoldalra visszatérő sikerágát és kapcsolódó tesztelvárásait. |
| REQ-001-08 | Verziózási szabály módosítása | Új tesztváltozatonként, nem commitonként nő a harmadik szám. A tulajdonos a 0.1.0-dev változatot már tesztelte, ezért most 0.1.1-dev, nem új kör vagy kiadás. |
| REQ-003-03 Excel, „n/a” | Adatszemantika cseréje, halasztva | Hiányzó érték, nem Nem, nulla vagy üres szöveg/kód. Az import előtt tisztázandó a hiány jelölése, kötelező mezők validációja, összesítés, export és esetleges régi helyettesítő értékek visszamenőleges kezelése; az eredeti adat nélkül nem azonosíthatók biztosan. Most nincs adatátalakítás. |

## Hatókör és ellenőrizhető eredmény

| Azonosító | Kötelező eredmény | Ellenőrzés |
| --- | --- | --- |
| R1 | Telepítés után a Belépés „Regisztráció” művelete magyar, mobilon is használható űrlapot nyit. | Böngésző, AC-01–02 |
| R2 | Egy címhez egy élő helyi levélhivatkozás tartozhat; érvényessége a kiadáskor beállított óraszám, alapból 24. | Automatikus, AC-03–05 |
| R3 | Egyszeri beváltáskor kizárólag az új User lép be, a meghívott is. Hibából nincs belépés. | Automatikus és böngésző, AC-06–08 |
| R4 | Megmarad az Admin, a saját adatok védelme és az egységes verziójelzés. | Regresszió és szemle, AC-09–10 |

**Nem része:** jelszó-visszaállítás, teljes fiókkezelés, új üzleti modulok, import, NAV, statisztikák, külső levélküldés, élesítés. A helyi levélbefogás a tesztben helyettesíti a postafiókot, nem bizonyít valódi kézbesítést.

## Meglévő megoldások és műszaki döntések

A requirements.txt Django 5.2.20-at rögzít. A gazda/forms.py, invitations.py, mail.py és models.py már tartalmaz név- és címellenőrzést, aláírt azonosítót, időkorlátot, SQLite-tranzakciót és privát levélbefogást. A gazda/views.py beváltása a mentett Account példányt kapja vissza, és a Django munkamenet-kezelését használja. Nem kell második tokenrendszer, külső szolgáltató vagy új csomag. A jelszó-visszaállítás meglévő fiókot feltételezne, itt ilyen még nincs.

**Tervezési döntések:** a név a meghívásnál már használt kötelező adat; közös függő rekord és időkorlát, új séma nélkül. Külön vendégűrlap a belépési útvonal alatt, mert a /regisztracio/ már a telepítőé. A nyilvános válasz nem árulja el, létezik-e a cím. Élő kérelem nem írható felül; elveszett levélnél lejárat után újra lehet kezdeni. Az előre lefoglalt cím átmenetileg akadályozhat új meghívást. Internetes nyitás előtt külön döntés kell visszaélés-korlátozásról, kézbesítésről és adatmegőrzésről; a helyi körnek nincs nyitott döntési akadálya.

## Átadás, üzemeltetés és változásnapló

Egyetlen függőleges szelet: [MAIR-003 feladat](../tasks/MAIR-003.md), MAIR-001 és MAIR-002 után. Elkülönített helyi próba, csak mesterséges adatokkal. Megfigyelés: kitakart hozzáférési napló, levéldarabszám és tesztjelentés. Visszalépés: korábbi kód és külön korábbi tesztállapot együtt; a közös táblában az új kérelmeket a régi kód is beválthatná. Nincs éles adatmozgatás.

v1.0 – Első terv, megvalósításra kész, nem átvételi igazolás. Szerződésváltozáskor indoklás, érintett R/AC azonosítók és új tervverzió szükséges.
