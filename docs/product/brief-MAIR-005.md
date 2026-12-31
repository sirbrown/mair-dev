# MAIR-005 – Bejövő számlák és partnerek

**Ready / v1.0** · második kör · 0.2.0-dev · dev/mair-round2 · alap: f9d5a67 · docs/product/brief-MAIR-005.md · [Fejlesztési szerződés](../tasks/MAIR-005.md)

## Tények, változások és hatás

Irányadó: `git show 3c08e98517949dca0dd018c0fc1691d4184d4275:docs/product/requirements.md`, nem az ág helyi követelményfájlja. Összevetés: 93f7fb6 → fenti cél.

- Közvetlen, kis hatás: REQ-007 menüút egységesített jelölése, nem új jogosultság. REQ-003 és REQ-001-09 változatlan, most megvalósítandó.
- Közvetett, nagy modellhatás: REQ-006-01 behúzásjavítás mellett számla helyett tételek kiválasztása és felhasználása. Ezért külön azonosítható tétel, sorszám, dátumok, eredeti számlaadatok és teljes csere szükséges; nem elég összesítés. A bevallási hivatkozások történeti megőrzését a későbbi tervben kell rendezni, nem szabad tartósan cserélhető sorazonosítóra építeni.
- Dokumentáció és adatvédelem: két kitöltési útmutató és éles bevallási példa hivatkozása, új források a későbbi kutatáshoz. Nem tesztanyag, nem másolandó. Nincs új számítási feladat itt.

## Cél és határ

A saját profilos gazdálkodó külön lépésben archiválja és importálja a NAV bejövő teljes XLSX-exportját, ellenőrzi és keresi a számlákat, saját partneradatait javíthatja. Siker: minden előírt mező visszaolvasható, hibás fájl nulla üzleti változással jár, más profil adata nem érhető el. REQ-003-01, -03…-07, REQ-007 teljes, REQ-001-09 az új folyamatban. Nem cél: -02/M2M, kimenő számlák, REQ-006 bármely felülete, számítás, XML, új statisztika, más importok, élesítés.

## Lehetőségek és döntések

A requirements.txt Django 5.2.20-at, a requirements-browser.txt Playwrightot tartalmaz; nincs XLSX-olvasó. A vizsgált Pythonban openpyxl, defusedxml és python-calamine sincs telepítve. Javasolt a nyílt openpyxl csak olvasó módban, képletek láthatók, defusedxml védelemmel és külön erőforráskorlátokkal. Fejlesztéskor rögzített, kompatibilis verziókkal, tiszta telepítéspróbával; nincs fizetős vagy távoli feldolgozás. Saját OOXML-olvasó túl sok típuskezelés, pandas felesleges memória és hiányérték-konverzió, natív calamine külön platformfüggés a Pi 5-ön.

A meglévő Django űrlapok, sablonok, profilkapu, ORM és SQLite elegendők. Méretkorlát mellett privát bináris adatbázismező: a mentés és törlés tranzakciós, nincs nyilvános médiaút; ár a növekvő adatbázis és mentés. Listázás ne olvassa a bináris mezőt. Tárhelyet és zárolási időt szintetikus terheléssel mérni kell. Az archívum külön életciklusú; számlák nem függhetnek törölhető partnertől sem.

## Sorrend és ellenőrzés

Egy kötelező szelet: profilvédett archívum → fájlonkénti import és partnerképzés → keresés, törlés, javítás → regresszió és független ellenőrzés. A szerződésben szereplő limitek, ütközési sorrend és partnerjavítási szabályok visszafordítható tervezési döntések, nem idézett követelmények. Nincs indulást blokkoló emberi döntés. REQ-006 kutatása külön folyamat. Tervezéskor csak helyi szerkezetvizsgálat történt, alkalmazástesztek nem futottak.
