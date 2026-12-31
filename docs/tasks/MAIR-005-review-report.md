# Független felülvizsgálat – MAIR-005 / 0.2.0-dev

- **Döntés: Javítás szükséges (Changes requested).**
- **Feladat és terv:** [MAIR-005 v1.0](MAIR-005.md), [termékterv v1.0](../product/brief-MAIR-005.md) @ `5127cb51785d31f6d26557f893af8dec00fa6aa3`, azóta változatlan. Követelmény: `git show 3c08e98517949dca0dd018c0fc1691d4184d4275:docs/product/requirements.md`.
- **Vizsgált ág:** dev/mair-round2, `f9d5a67` → `e49ce60f3b92affcdb86e8306f6187b5b368a8b9`. [Átadás](MAIR-005-builder-handoff.md) és bizonyíték: `4fcaa51de585e6de3ac4080025f5e3c43094dcd7`.
- **Ellenőr:** web-reviewer, 2026-12-31 (Budapest). Helyi Linux, Python 3.13.5, Django 5.2.20, SQLite, Chromium 156.0.8078.159.

## Összefoglaló

Az előírt próbákon túl két, a tesztkészletből hiányzó esetet igazoltam. A munkafüzetben névhez rendelt képlet átjut az ellenőrzésen. A gépi partnerbe olyan adat menthető, amelyet a saját szerkesztője változtatás nélkül elutasít. A változásnapló frissítése az átadás szerint a megrendelőre vár.

## Elfogadási feltételek

| Pont | Minősítés | Független bizonyíték |
|---|---|---|
| AC1 | Igazolt | Django végpontmátrix és Chromium: User/Admin, vendég, profil nélkül, idegen és vegyes kijelölés írás nélkül, CSRF, metódusok, két profil azonos üzleti kulccsal. |
| AC2 | Nem teljesül – F-01 | Kettős név, időbélyeg, külön import, bájtegyező letöltés, archívtörlés és üres állapotok rendben. Fájlszám-, méret-, ZIP- és sorhatár, sérült csomag, cellaképlet, makró és külső kapcsolat próbái sikeresek; a névhez rendelt képlet kivétel. |
| AC3 | Igazolt a megadott példákon | 38+36 külön várt érték, oszlopcsere, módosító/deviza, hosszú XML-szám, dátum, tört, negatív, nulla/Nem/hiány; böngészőben fejlécbeli vevőeltérés mellett siker, helyes sorhiba. Tételszint: K-01. |
| AC4 | Igazolt | Az üzleti állapot összevetése sémahibánál, ismételt kulcsnál, árva és hiányzó tételnél, utolsó sor és kényszerített partnerírás hibájánál; párhuzamos ismétlés, vegyes köteg, törölt fejléc helyreállítása rövidebb tétellistával. |
| AC5 | Nem teljesül – F-02 | Normál partnerkezelés, duplikáció, kézi védelem, gépi frissítés, változatlan számlakép, kaszkád, lapozás és részletek sikeresek. Mind a 74 mező mindkét rendezési iránya és külön saját, a tárolt értékre futtatott 74 keresés sikeres. |
| AC6 | Részben igazolt – F-03 | 360 és 1280 px: billentyűzet, fókusz, címkék, hibák akadálymentes jelölése, aktuális menü, belső görgetés, oldalszélesség. Verzió belépéskor és belül megfelelő; napló- és fiókizolációs jelzőpróbák sikeresek. Mérés lent. |

## Megállapítások

### F-01 – Névhez rendelt képlet elfogadása (közepes, AC2)

`gazda/invoice_import.py:108–115`: a név definíciójánál csak a szögletes zárójelet vizsgálja. A szintetikus `xlsx()` munkafüzethez az openpyxl `DefinedName("Proba", attr_text="SUM(1,2)")` definícióját adtam. A megerősített feltöltés és az import is 302-vel sikerült, a számla létrejött. A szerződés képletes dokumentumnál archiválás előtti elutasítást ír elő. Ez nem igazol szerveroldali képletvégrehajtást. A fejlesztő kezelje a számított névdefiníciókat is, az ártalmatlan tartományhivatkozásoktól megkülönböztetve; legyen regresszió feltöltéskor és importkor, változatlan adatállapottal.

### F-02 – A gépi partner nem felel meg a profil formátumának (közepes, AC5)

`gazda/invoice_import.py:371–376`, `gazda/invoice_views.py:357–358`, `gazda/forms.py:105–109`. Szintetikus fejlécben `seller_country="hu"`, `seller_postal="1"`. Import sikerült, a gépi partner így tárolódott. Saját szerkesztőjében megnyitva és változatlanul mentve Chromium 360×820 és 1280×820 mellett egyaránt HTTP 400, mindkét mező hibás. A felhasználó így például csak a név javításához más adatokat is kénytelen módosítani. A gépi létrehozás és frissítés is használja a profil szerinti közös érvényesítést. Az eredeti számlaadat ne csonkuljon; nem elfogadható partneradatnál még írás előtt jelezze a forrásmezőt és sort. Tesztelendő a teljes fájl változatlansága és az érvényes partner visszamentése.

### F-03 – Változásnapló (alacsony, AC6, átadási teendő)

`CHANGELOG.md:6` legfrissebb változata 0.1.2-dev. Az átadás szerint a megrendelő kifejezetten a felülvizsgálat után frissíti. Nem önálló kódhiba; a következő átadás előtt a felelős vezesse át a végleges azonosítókat.

### K-01 – Tisztázandó vevőellenőrzés

`gazda/invoice_import.py:329–349`: egyező fejléc és eltérő tételbeli vevői törzsszám mellett saját próbában nulla figyelmeztetés volt. Csak a fejléc tartalmazza mindhárom adószámrészt. A tervező pontosítsa, kell-e a külön megőrzött tételbeli törzsszámra is figyelmeztetés; ezt nem számítottam külön igazolt hibának.

## Elvégzett ellenőrzések

- Új virtuális környezet a két requirements-fájlból, `pip check`, `python manage.py migrate --noinput`, `check`, `makemigrations --check --dry-run`: rendben, nincs hiányzó migráció. Külön ideiglenes adatbázis, napló, helyi levélkönyvtár, új titok és telepítőkód.
- `python manage.py test`: 54/54 sikeres, 67,283 s. `python scripts/browser_check.py` és `python scripts/browser_check_mair005.py` helyi Chromiummal, külön kimenettel: mindkettő sikeres 360 és 1280 px-en.
- Az első próbában a forrásfa alatti naplóhelyet az alkalmazás helyesen letiltotta, ezért a régi böngészőteszt naplópróbája megállt. A változatlan kód ideiglenes Git-archívumából, mellette privát naplóval ismételtem. A régi migrációs teszt relatív Git-útvonalához a tesztpéldány gyökerét külön meg kellett adni (`GIT_WORK_TREE`, `GIT_DIR`); enélkül 1 környezeti hiba volt. Tesztet nem módosítottam.
- `bash scripts/mair005_migration_check.sh`: üres és f9d5a67-adatbázis, additív 0004, változatlan korábbi fiók és profil; mentésből a régi kóddal belépés és profilmegnyitás sikerült, visszamigrálás nélkül.
- `python scripts/mair005_benchmark.py`: 500 fejléc, 50 000 tétel, 1 partner. Archiválás 6,779 s; import 28,598 s (ellenőrzés 13,106 s, írás 15,492 s); csúcs RSS 123,0 MiB, SQLite 7,0 MiB. Más próbákkal párhuzamos egyszeri mérés, nem teljesítménygarancia.

## Határok és következő lépés

A forrásminta magánjellegű helyi szerkezeti szemléje a két lap és 39 (38 + opcionális), illetve 36 oszlop címének egyezését igazolta. Az alkalmazáspróbák kizárólag mesterséges adatokkal futottak. Ideiglenes környezet, képek és próbaadatok eltávolítva. Képernyőolvasó hangkimenetét, éles integrációt és külső CI-t nem vizsgáltam. A fejlesztő javítsa F-01 és F-02 eseteit, a tervező tisztázza K-01-et; az új kódazonosítón ismételt független ellenőrzés szükséges. Ez nem kiadási engedély.

---

## Ismételt független ellenőrzés – 2026-12-31, Budapest

**Aktuális döntés: Továbbadható a következő ellenőrzési kapura (Pass for next gate).** F-01 és F-02 lezárva, K-01 teljesül. Nincs új igazolt akadály. A fenti döntés a korábbi kódra vonatkozott.

- **Ellenőr:** web-reviewer. MAIR-005, dev/mair-round2, 0.2.0-dev. Összevetés: `f9d5a67` → `d91467372fe405a03cdec107fc1eba1ff33efc51`. [Javítási átadás](MAIR-005-builder-handoff.md) @ `389cc648cbf2ebf6397dbd02872bc57fa03c04d8`; dokumentáció @ `6c9c0b8`. A javítás óta nincs alkalmazás- vagy tesztkódváltozás.
- **Alap:** a fent rögzített `3c08e985` követelmény Gitből olvasva, a `5127cb5` v1.0 feladat és szülőterv változatlan. Az [AC3 Ready v1.1 pontosítás](MAIR-005-addendum.md) @ `2659da299bd0e34d9712beac01e9f7b5aacfed85` önálló tételszintű összevetést ír elő, nem enyhíti az eredeti feltételeket.

### Elfogadási feltételek és megállapítások

| Pont | Minősítés | Megismételt ellenőrzés |
|---|---|---|
| AC1 | Igazolt | Django végpontpróbák és Chromium: szerepek, vendég, profilhiány, idegen és kevert azonosítók, CSRF, metódusok, profilok közötti elkülönítés. |
| AC2 | Igazolt – F-01 lezárva | Archív életciklus, kettős név, üres állapotok, bájtegyezés, határok és hibás csomagok. A közös névszűrő csak belső tartományalakokat enged. Saját SUM és AVERAGE névképlet: feltöltés és előre eltárolt példány importja egyaránt 400, előbbinél nincs új archívum, egyiknél sincs üzleti változás. A regresszió külön munkalapszintű nevekre és megengedett tartományokra is lefutott. |
| AC3 | Igazolt – K-01 lezárva | 38+36 mező, oszlopcsere, módosító, deviza, pontos számok, dátum és hiányértékek. Saját öt tételnél egyező fejléccel pontosan a 2., 4., 6. fizikai sorra jelzett; a két hiány NULL, az eltérés megmaradt. Fordított esetben csak fejlécjelzés. Chromium mindkét szélességen együtt mutatta a sikert és a 2. tétellapi sor figyelmeztetését; hibás sorszámnál sor- és mezőhiba. |
| AC4 | Igazolt | Séma-, kulcs-, kapcsolat- és íráshibák visszagörgetése, párhuzamos ismétlés, vegyes köteg és törölt számla rövidebb tétellistás helyreállítása. Saját ötszámlás fájlban az utolsó fejléc hibás ország- és irányítószáma miatt 400, jelzés a 6. sorra, változatlan számlák, tételek, partnerek és archív bájtok. |
| AC5 | Igazolt – F-02 lezárva | A mentés előtt a PartnerForm ellenőriz, még az első üzleti írás előtt. Hibás gépi létrehozás és frissítés elutasítva; érvényes gépi partner változtatás nélkül visszamenthető. Kézi védelem, duplikáció, törlés, változatlan számlakép, kaszkád, keresés, mind a 74 mező kétirányú rendezése, lapozás és részletek rendben. |
| AC6 | Igazolt – F-03 átadási adminisztráció | Billentyűzet, fókusz, címkék, hibák akadálymentes jelölése, aktuális menü, belső görgetés, oldalszélesség, verzió és naplójelzők rendben. A változásnapló 0.2.0-dev bejegyzése és kódhivatkozása elkészült; a véglegesítés alább. |

### Futtatás, korlátok és átadás

- Helyi Debian Linux, Python 3.13.5, Django 5.2.20, SQLite, Chromium 156.0.8078.159. A kód Git-archívumából új virtuális környezet a két függőséglistával, elkülönített adatbázis, napló, helyi levéltár és új titkok. Az eredeti munkafüzetből csak a két lap és a 39 (38 + opcionális), illetve 36 oszlop szerkezeti egyezését ellenőriztem helyben. Minden alkalmazáspróba szintetikus.
- `pip check`, `python manage.py migrate --noinput`, `check`, `makemigrations --check --dry-run`: rendben. `python manage.py test`: **57/57**, 95,374 s. Mindkét böngészőszkript (`browser_check.py`, `browser_check_mair005.py`) 360 és 1280 px-en sikeres. A külön Django-klienspróbában a localhost fejlécet a gazdaszűrő elutasította; az engedélyezett 127.0.0.1 címmel mindhárom ellenpróba sikeres, beállításmódosítás nélkül.
- `bash scripts/mair005_migration_check.sh`: üres és korábbi adatbázis, változatlan fiók és profil, visszaállított másolat régi kóddal sikeres. `python scripts/mair005_benchmark.py`: 500 fejléc, 50 000 tétel, 1 partner; archiválás 13,653 s, import 48,361 s (28,833 + 19,528 s), csúcs RSS 124,7 MiB, SQLite 7,6 MiB. Egyszeri, más próbákkal párhuzamos mérés.
- Az ideiglenes példányt és bizonyítékait eltávolítottam. Nem volt külső CI, éles integráció, külső levél vagy képernyőolvasós hangpróba. **F-03:** a koordinátor az átadás előtt véglegesítse a változásnapló dátumát, állapotát és azonosítóit. Ez a döntés nem összevonási vagy kiadási engedély.
