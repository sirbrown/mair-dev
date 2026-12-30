# Független felülvizsgálat – MAIR-004 / 0.1.2-dev

- **Döntés: Javítás szükséges (Changes requested).**
- **Feladat és terv:** [MAIR-004 v1.0](MAIR-004.md), [termékterv v1.0](../product/brief-MAIR-004.md) @ `0210ebfab922b8ec78b097ed4762ddfd3c562c66`. Alap: `93f7fb606e90f7de8b044b6c9bb6a7e7c1289ecb:docs/product/requirements.md`.
- **Vizsgált ág:** dev/mair-round1, `b6c8b5d420eaf8d040764a624515b4956919c93c` → `e18a2f431055a0ba8d803d4f7cf979825128c14d`. [Átadás](MAIR-004-builder-handoff.md): `191d959a5941453d95f1ead5b67467bbf50ab7ca` (csak dokumentáció és bizonyíték). Az eredeti feladat és terv változatlan.
- **Ellenőr:** web-reviewer, 2026-12-31 (Budapest).
- **Környezet:** helyi Linux, Python 3.13.5, Django 5.2.20, fájlalapú SQLite, Chromium 156.0.8078.159, 360 és 1280 px. Csak szintetikus fiókok és helyi levélbefogó.

## Összefoglaló

Mind a 40 teszt és a két előírt böngészőút sikeres, de külön próbában a már lefokozott Admin folyamatban lévő mentése átírta a linkek érvényességét. Érvényes hosszú számlaszám mobilon kilóg, és egy jelzett telepítési hiba nem kereshető vissza. A fejlesztő javítsa és fedje le a három esetet, majd új kódverzión ismételt ellenőrzés szükséges. Ez nem termékátvétel vagy telepítési engedély.

## Elfogadási feltételek

| Feltétel | Állapot | Független bizonyíték | Hiba |
|---|---|---|---|
| AC-01 | Nem teljesült | DiagnosticsTest: űrlap, belépés, link, HTTP-hibák, CSRF, Host, levél és mesterséges 500 helye, verziója rendben. Chromium: számlasorhiba és 404. A REQ-001-10 szerinti teljes körből a hiányzó telepítőkód GET hibája kimaradt. | F-03 |
| AC-02 | Igazolt | DiagnosticsTest: próbajelek, 0600, 5 MiB/3 beállítás, csökkentett küszöbű forgatás és szűrt stderr. Saját 404: azonos fejléc-, HTML- és naplóazonosító, útvonal és kérdéssor nélkül. Chromium: protokollhiba és naplószűrés. | — |
| AC-03 | Igazolt | LifecycleTest és Chromium: szűrő, üres lista, meghívás, oda-vissza szerepváltás, következő kérés jogosultsága, közvetlen Vendég/User tiltás. | — |
| AC-04 | Igazolt | Mindkét indító út, GET és beváltás, megőrzött fiók és profil, inaktív belépés és régi munkamenet kizárása (LifecycleTest, Chromium). | — |
| AC-05 | Igazolt | LifecycleTest, ParallelTest, Chromium: régi/új jelszó, cél-, lejárati és egyszeriségi ellenőrzés, újralétrehozás, levélhiba és párhuzamos beváltás egy sikerrel. | — |
| AC-06 | Igazolt | Három tiltás, külön kapcsolaton kölcsönös inaktiválás. A change_account írási foglalása megelőzi a jogosultság és a többi aktív Admin vizsgálatát. | — |
| AC-07 | Igazolt | GET, Mégse, hibás és idegen megerősítés, köztes hibánál visszagörgetés, kaszkád és másik profil védelme; Chromium: megszakítás és törlés. | — |
| AC-08 | Nem teljesült | A fióksorok kapui, CSRF, metódus, mezők, idegen munkamenet és egységes nyilvános válasz rendben; a konfiguráció írása elavult joggal sikerül. | F-01 |
| AC-09 | Igazolt | Profilkapu előtte/utána; csak kötelezők és minden opcionális mező két számlával, visszaolvasás (LifecycleTest, Chromium). | — |
| AC-10 | Igazolt | Sémaszélek, hibás második sor és kötelező mező, párhuzamos létrehozás, elavult módosítás; böngészőben javítás, ürítés, csere és eltávolítás. | — |
| AC-11 | Igazolt | Tulajdonos szerinti szűrés és idegen mezők tiltása, két User és Admin elkülönítése. InvitationMigrationTest: régi kód, másolt adatbázis, profil, munkamenet, meghívás és visszaállítás. | — |
| AC-12 | Nem teljesült | Mindkét szélességen helyes szerepmenük, aktuális hely, fókusz, címkék és billentyűs műveletek a szokásos adatokkal. Külön 34 karakteres értéknél vízszintes görgetés. | F-02 |
| AC-13 | Igazolt | Teljes regresszió, mindkét Chromium-út: egyszeri telepítés, belépés/kilépés, konfiguráció újraindítás után, meghívás, önregisztráció, azonnali belépés, ütközés és linkvédelem; egyszeri 0.1.2-dev lábléc. Az új szerepváltással kapcsolatos eltérés AC-08 alatt. | — |

## Megállapítások

### F-01 – A konfiguráció mentése nem ellenőrzi újra az Admin-jogot

**Magas, igazolt jogosultsági hiba.** `gazda/views.py:168–181`, különösen a feltétel nélküli UPDATE. Két aktív Admin, külön CSRF-es Django-kliens és SQLite-kapcsolat. B konfigurációs POST-ját a sikeres ConfigurationForm.is_valid után megállítottam; A másik szálon a rendes szerepváltó POST-tal lefokozta B-t (302), majd folytattam B mentését. Csak az időzítést szabályoztam, az írást és a jogosultságvizsgálatot nem helyettesítettem. B mentése 302, az érvényesség 24 helyett 13 óra, következő GET-je 403. Elvárt: 403 és változatlan 24 óra. A visszavont jogosultság így a további linkekre is hat. **Fejlesztő:** a konfiguráció módosítását is írási foglalással kezdett tranzakcióban, frissen ellenőrzött aktív Admin-szereppel és fiókverzióval végezze; kétkapcsolatos regresszióval ellenőrizze.

### F-02 – A mentett számlaszám kilóg a mobilnézetből

**Közepes, igazolt megjelenítési hiba.** `gazda/templates/gazda/profile.html:26`, `gazda/static/gazda/site.css:187`. A common.xsd:296–305 szerinti 34 karakteres nemzetközi alak (két nagybetű, két számjegy, majd 30 W) mentése 302. A mentett profil GET HTML-jét a tényleges site.css-sel Chromium 360×800 nézetben megjelenítve a számlasor túlnyúlik a kártyán; scrollWidth 612, innerWidth 360. A teljes szám csak oldalirányú görgetéssel olvasható. **Fejlesztő:** a számlalista elemeire is alkalmazzon szótörést, és maximális hosszúsággal ellenőrizze, hogy az oldal szélessége nem haladja meg a nézetét.

### F-03 – A hiányzó telepítőkód jelzése azonosító nélkül jelenik meg

**Közepes, igazolt naplózási hiány.** `gazda/views.py:105–107`, `gazda/templates/gazda/setup.html:15–17`. Üres, migrált próbán a beállítást csak a kérésre üresre felülírva GET /regisztracio/ → 200, „A telepítői kód nincs beállítva” hiba, X-Error-ID és naplóbejegyzés nélkül. Az üzemeltető nem tudja az esetet azonosítóval visszakeresni. **Fejlesztő:** a megjelenített konfigurációs hibát külön biztonságos okkóddal rögzítse, és tesztelje a fejléc, HTML és napló egyezését a kód kiírása nélkül.

## Elvégzett ellenőrzések

| Parancs / eljárás | Eredmény |
|---|---|
| git diff b6c8b5d e18a2f4 és git diff --check; régi tesztelvárások szemléje | A 400-as idegen profilparaméter, egységes levélhibanyugta, dinamikus ID normalizálása és historikus modell indokolt. A korábbi hozzáférési napló ellenőrzése helyett a futó szerver kimenetének szűrését vizsgálja a böngészőteszt. |
| python manage.py migrate --noinput; check; makemigrations --check --dry-run | Üres adatbázis frissült; 0 rendszerhiba, nincs hiányzó migráció. |
| python manage.py test -v2 | 40/40, 58,257 s. Az első két archívumos futásban a régi kódot kiolvasó git archive nem talált Git-adattárat. Az eredeti helyi .git könyvtárat GIT_DIR-ként megadva a teljes csomag változtatás nélkül sikerült. A kódmappába eső első naplócél helyett a végső próba külön privát könyvtárat használt, mód 0600. |
| python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$D/images" | 360 és 1280 px SIKER. A két fióklista és a külön hosszú számlasor képernyőképét vizuálisan is ellenőriztem. |
| Külön Django-kliens és Chromium-próbák | 404 korreláció sikeres; F-01–03 reprodukálva a fenti lépésekkel. |

## Határok és következő lépés

A vizsgált kód git archive másolatán, ideiglenes MAIR_DB_PATH, MAIR_MAIL_PATH, MAIR_LOG_PATH és friss titkok mellett futottak a próbák. A külön próbafájlok, képek, naplók és adatbázisok nem részei a jelentésnek. Nem történt éles, külső levelezési, más böngészős vagy fizikai telefonos vizsgálat. A meglévő adatbázist, levéltárat és local_start.sh fájlt nem használtam. A javítás után a fejlesztő adjon új kódazonosítót és a három új regresszió eredményét; az ellenőr ismételje meg a teljes helyi próbát.

---

## Ismételt független felülvizsgálat – 2026-12-31, Budapest · web-reviewer

**Aktuális döntés: Továbbadható a következő ellenőrzési szakaszba (Pass for next gate).** Mindhárom korábbi hiba lezárva, új akadályt nem találtam. A fenti döntés az első kódváltozatra vonatkozik.

**Hatókör:** MAIR-004 v1.0, 0.1.2-dev, dev/mair-round1. A fenti követelményalap (93f7fb6), feladat és termékterv (0210ebf) változatlan mérce. Vizsgált különbség: b6c8b5d → `a1221b37cd65df6c772c2526ea026eaa9c523934`, külön a javítások az e18a2f4 óta. Az [átadás](MAIR-004-builder-handoff.md) `8505bda93b8c777c243fdc4941f16415d155a5c5` csak dokumentációt és bizonyítékot módosít. A korábbi tesztelvárások fent részletezett változásai továbbra is indokoltak.

### Korábbi megállapítások

- **F-01 (magas) – lezárva.** A gazda/views.py configuration mentése írási foglalás után ugyanabban a tranzakcióban ellenőrzi az aktív Admin azonosítóját és verzióját. A ParallelTest két külön kapcsolattal az érvényesítés után megállított kérést lefokozás és lefokozás utáni visszaemelés esetén is 403-mal zárta. A beállítás nem változott, friss jogosult kérés menthetett.
- **F-02 (közepes) – lezárva.** A site.css már a számlalista elemét is tördeli. A browser_check.py mentés után a teljes 34 karakteres értéket megtalálta, a listaelem és a dokumentum szélessége is megfelelő 360 és 1280 px-en. A kitakart mobilképen a sor a kártyán belül marad.
- **F-03 (közepes) – lezárva.** A gazda/views.py setup ága naplózza a hiányzó beállítást. A regresszión túl külön Django-klienssel üres telepítőkód mellett GET és POST: 200, kérésenként eltérő UUIDv4, egyező fejléc, HTML és napló, ok: hiányzó_telepítőkód. Nincs létrejött fiók vagy visszaírt kódjel. Az ismeretlen út telepítés előtt szabályos 302; telepítés után belépve 404, azonosító-egyezés, a próbajel nem látszik sem a válaszban, sem a naplóban. Fájlmód: 0600.

### Elfogadási feltételek a javított kódon

| Feltétel | Állapot | Újrafuttatott bizonyíték |
|---|---|---|
| AC-01 | Igazolt | DiagnosticsTest: kezelt és váratlan hibák, 500 helye és verziója; böngészős űrlaphiba, 404; F-03. |
| AC-02 | Igazolt | Próbajelek kizárása, forgatás, jogosultság, szűrt tartalék napló, szerverkimenet; külön klienspróba. |
| AC-03 | Igazolt | Szűrés, üres lista, meghívás, szerepváltások és közvetlen hozzáférések; LifecycleTest és Chromium. |
| AC-04 | Igazolt | Mindkét reaktiválási út, megőrzött adatok, régi munkamenet kizárása. |
| AC-05 | Igazolt | Jelszócsere, érvénytelen és lejárt linkek, újralétrehozás, levélhiba, párhuzamos beváltás egy sikerrel. |
| AC-06 | Igazolt | Három utolsóAdmin-tilalom és párhuzamos kölcsönös inaktiválás; foglalás a számlálás előtt. |
| AC-07 | Igazolt | Megszakítás, hibás megerősítés, saját adatok kaszkádja, köztes hiba visszagörgetése, másik profil védelme. |
| AC-08 | Igazolt | CSRF, metódus, mezők, idegen munkamenet, egységes nyilvános válasz, F-01. |
| AC-09 | Igazolt | Profilkapu, minimális és teljes mentés, két számla visszaolvasása. |
| AC-10 | Igazolt | Sémaszélek, hibás sor javítása, ürítés, számlacsere és eltávolítás, létrehozási és verzióütközés. |
| AC-11 | Igazolt | Két User és Admin elkülönítése; régi SQLite-másolat migrációja és korábbi állapot visszaállítása. |
| AC-12 | Igazolt | Két szélességen szerepmenük, fókusz, billentyűzet, címkék, szélességek; asztali fióklista és mobilprofil kézi szemléje, F-02. |
| AC-13 | Igazolt | Teljes regresszió és Chromium: telepítés, munkamenetek, konfiguráció újraindítás után, mindkét regisztráció, ütközések, linkek, egyszeri verziójelzés. |

### Futtatás és határok

Linux, Python 3.13.5, Django 5.2.20, fájlalapú SQLite, Chromium 156.0.8078.159. A javított commit git archive másolatán, a migrációs próbához megadott helyi GIT_DIR mellett, elkülönített ideiglenes adatbázisokkal, helyi levélbefogóval, naplókkal és friss titkokkal, kizárólag szintetikus adatokon:

- `git diff --check b6c8b5d a1221b3`: tiszta. `python manage.py migrate --noinput`, `check`, `makemigrations --check --dry-run`: sikeres, 0 rendszerhiba, nincs hiányzó migráció.
- `python manage.py test -v2`: 42/42 sikeres, 54,429 s.
- `python scripts/browser_check.py --chromium /usr/bin/chromium --output "$D/images"`: 360 és 1280 px sikeres.

A próbafájlok nem kerültek a tárolóba. A meglévő adatbázis, levéltár és local_start.sh érintetlen. Nem vizsgáltam külső levelezést, éles kiszolgálást, fizikai telefont vagy másik böngészőt. **Következő lépés:** a koordinátor átadhatja a változatot a megrendelőnek helyi átvételi próbára. Ez nem összeolvasztási vagy telepítési engedély.
