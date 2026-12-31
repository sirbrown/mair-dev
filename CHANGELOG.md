# MAIR – fejlesztési változásnapló

A dátum a helyi fejlesztői változat független ellenőrzésének napja. A bejegyzés nem jelent éles kiadást.
A „Kód” az átadott alkalmazás utolsó kódcommitja; a feladatazonosító az ellenőrzési jegyzőkönyvre mutat.

## 0.2.0-dev – ellenőrzés alatt

- **Adózás / Számla import:** a teljes bejövő NAV XLSX feltöltése és kijelölt fájlok importja külön művelet. Az eredeti fájl letölthető; törlése nem törli a számlákat. Hibás fájlból sem számla, sem partner nem módosul.
- **Számlák:** keresés, rendezés, tételnézet, logikai törlés. Újraimportkor az azonos számla visszaáll és teljes tétellistája cserélődik. Eltérő vagy hiányzó vevői törzsszámnál a tételsor is figyelmeztetést kap.
- **Partnernyilvántartás:** profilonkénti kezelés, a kézi javítások megőrzésével. A névhez rendelt képleteket kiszűrjük, a gépi partnerre is a szerkesztő ellenőrzései érvényesek.
- **Frissítés:** függőségek telepítése és migráció a README szerint. NAV API és bevallás még nincs.

[MAIR-005](docs/tasks/MAIR-005-review-report.md) · Kód: `d914673` · Független ellenőrzés folyamatban.

## 0.1.2-dev – 2026-12-31

- **Hibanapló:** a várt és váratlan hibák azonosító alapján visszakereshetők. A napló a technikai okot is rögzíti, a jelszavak és meghívólinkek nélkül.
- **Adminisztráció / Felhasználókezelés:** aktív és inaktív fiókok listázása, szerepkörváltás, jelszó-visszaállítás, inaktiválás, újraaktiválás és megerősített végleges törlés. Az utolsó aktív Admin védett. A végleges törlés a kapcsolódó gazdálkodói adatokat is törli.
- **Felhasználói fiók / Gazdálkodói profil:** a profil később is rögzíthető, szerkeszthető, opcionális adatokkal és több bankszámlával bővíthető. A menü külön mutatja a főmenüt és az almenüt.
- **Javítások:** jogosultságvesztés után a korábban indított konfigurációmentés sem engedélyezett. A hosszú bankszámlaszám elfér mobilon. A hiányzó telepítőkód hibája is kap azonosítót.
- **Frissítés:** adatbázis-migráció szükséges. A NAV- és ONYA-hozzáférések tárolása még nem része ennek a változatnak.

[MAIR-004](docs/tasks/MAIR-004-review-report.md) · Kód: `a1221b3` · Ellenőrzés: `d7aa3d8` (42/42 teszt)

## 0.1.1-dev – 2026-12-30

- **Önálló regisztráció:** a Vendég a belépési oldal Regisztráció gombjával Admin-meghívás nélkül is indíthat User-regisztrációt.
- **Automatikus belépés:** az első jelszó mentése után az önállóan regisztráló és a meghívott felhasználó is a saját profiljára jut.
- **Ismételt kérés:** érvényes link esetén nem készül újabb levél, az eredeti lejárat nem változik.

[MAIR-003](docs/tasks/MAIR-003-review-report.md) · Kód: `3bdb75f` · Ellenőrzés: `b6c8b5d` (27/27 teszt)

## 0.1.0-dev – 2026-12-29

- **Verziójelzés:** az alkalmazás verziója megjelenik az oldalak láblécében.
- **Meghívás:** az Admin által meghívott User egyszer használható linken maga állítja be első jelszavát. A link alapértelmezésben 24 óráig érvényes; az Admin az új meghívók érvényességi idejét módosíthatja. A tesztlevelek helyi fájlba kerülnek, külső kézbesítés nélkül.

[MAIR-002](docs/tasks/MAIR-002-review-report.md) · Kód: `f2c4598` · Ellenőrzés: `697d3d2` (16/16 teszt)

## Számozatlan alapváltozat – 2026-12-27

- **Első belépés:** első Admin regisztrációja egyszer használható telepítői kóddal, User létrehozása, be- és kijelentkezés.
- **Gazdálkodói profil:** a kötelező adatok mentése és megtekintése. Az Admin és a User csak a saját gazdaságához fér hozzá.
- **Javítás:** az irányítószám ellenőrzése a NAV-sémához igazodik.

[MAIR-001](docs/tasks/MAIR-001-review-report.md) · Kód: `c101caa` · Ellenőrzés: `40d7697` (7/7 teszt)

## Frissítési szabály

Minden új, tesztelésre átadott verzióhoz az átadás előtt kerüljön új bejegyzés a lista tetejére.
A fejlesztő a legutóbbi átadáshoz képest írja le az új és módosult funkciókat, javításokat,
esetleges adatbázis-frissítést és ismert korlátokat. Az egyazon változat átadása előtti javítások
egy bejegyzésbe kerüljenek. A koordinátor a független ellenőrzés után egyeztesse a verziót
a mair/settings.py MAIR_VERSION értékével, és rögzítse a dátumot, a feladatot, a kódcommitot,
a jegyzőkönyv hivatkozását, commitját és a teszteredményt. Hiányzó bejegyzéssel nincs átadás.
