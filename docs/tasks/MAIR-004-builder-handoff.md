# Fejlesztői átadás — MAIR-004 v1.0

A 0.1.2-dev helyi változatban a felhasználó a hibaazonosítóval kérhet segítséget, az
Admin kezeli a fiókok életciklusát, a bejelentkezett fiók pedig bármikor szerkesztheti
saját gazdálkodói profilját és számlasorait. A menü megmutatja az elérhető funkciók
hierarchiáját és az aktuális helyet.

- **Szerződés:** [feladat](MAIR-004.md), [termékterv](../product/brief-MAIR-004.md)
  @ `0210ebfab922b8ec78b097ed4762ddfd3c562c66`; követelmények:
  `93f7fb606e90f7de8b044b6c9bb6a7e7c1289ecb:docs/product/requirements.md`.
- **Kódcommit:** `e18a2f431055a0ba8d803d4f7cf979825128c14d`, helyi `dev/mair-round1`.
- **Érintett területek:** `gazda/error_tracking.py` és a helyi `runserver` adapter;
  `gazda/account_views.py`, `invitations.py`, kapu, munkamenet-verzió és
  `0003_account_lifecycle_and_profiles`; `ProfileForm` és számlasorok; felület, README,
  Django-tesztek és Chromium-próba.
- **Státusz:** fejlesztői ellenőrzés sikeres, mind a 13 kritériumhoz van bizonyíték; független felülvizsgálatra kész.

## Újrafuttatás és eredmények

A repó gyökeréből, a README szerinti környezetben, Bash-ben:

~~~bash
umask 077
proba=$(mktemp -d)
export MAIR_DB_PATH="$proba/proba.sqlite3" MAIR_MAIL_PATH="$proba/levelek" MAIR_LOG_PATH="$proba/hibak.jsonl"
read -r MAIR_SECRET_KEY MAIR_SETUP_CODE < <(python -c 'import secrets; print(secrets.token_hex(32), secrets.token_hex(24))')
export MAIR_SECRET_KEY MAIR_SETUP_CODE
python manage.py migrate --noinput
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$(mktemp -d)"
~~~

A Django-teszt külön fájlalapú SQLite-t használ. A böngészőszkript szélességenként
új, saját ideiglenes SQLite-ot, helyi levélbefogót, naplót, telepítőkódot és titkot
használ; csak saját próbapéldányt indít. [Kitakart futási összesítő](../evidence/MAIR-004/ellenorzes.md).

## Elfogadási térkép

| AC | Hol és mit ellenőriztünk |
|---|---|
| AC-01 | `DiagnosticsTest`: alkalmazáshibák, CSRF, Host, levélírás, mesterséges 500, pontos kódhely és verzió, válasz–napló ID. Chromium: hibás számlasor, 404 és az alkalmazás előtt elutasított HTTP-kérés. |
| AC-02 | `DiagnosticsTest`: egyedi szivárgásjelzők, 0600, byte-alapú 5 MiB / három példány, kicsinyített tesztküszöbbel forgatás, nem írható cél → szűrt stderr. Chromium: linkek, jelszavak, konfigurációs titkok és szintetikus mezők nem kerülnek a naplókba. |
| AC-03 | `LifecycleTest` és Chromium: szűrés és üres lista, meghívás, előléptetés és lefokozás; a másik aktív munkamenet következő kérése már az új jogosultsággal fut. Vendég/User közvetlen GET/POST kizárása. |
| AC-04 | `LifecycleTest` és Chromium: Admin és Vendég indítás, GET nem aktivál, visszatérés az eredeti fiókhoz/profilhoz, régi munkamenet nem éled fel. Django: inaktív állapotban helyes jelszóval sem lehet belépni. |
| AC-05 | `LifecycleTest`, `ParallelTest`: régi/új jelszó, téves és módosított link, határpillanat, ismétlés, újralétrehozás, levélhiba és két külön kapcsolat egyetlen sikerrel. Chromium: beváltás után külön bejelentkezés az új jelszóval. |
| AC-06 | `LifecycleTest`, `ParallelTest` és kódszemle: mindhárom utolsóAdmin-tilalom, két egyidejű, egymást kizáró kérés külön SQLite-kapcsolaton. Az írási foglalás a friss olvasások előtt van. |
| AC-07 | `LifecycleTest`: GET, pontatlan és másik célra kötött megerősítés, köztes hibánál teljes visszagörgetés, kaszkád és másik profil védelme. Chromium: külön összegzés, billentyűs Mégse, majd tényleges törlés. |
| AC-08 | `LifecycleTest` és kódszemle: CSRF, metódus, mezőinjektálás, idegen munkamenet, elavult cél és az íráson belül megváltozott szerep. Nyilvános válasz azonos, az ID-t és a CSRF-maszkolást leszámítva. |
| AC-09 | `LifecycleTest`: profilkapu, meglévő fiók független a profiltól, minden opcionális és két bankszámla. Chromium: első mentés csak a kötelezőkkel és külön első mentés minden opcionálissal, újratöltéssel. |
| AC-10 | `LifecycleTest`, `ParallelTest`: érvénytelen második sor, sémaszélek, kötelező mező, két létrehozás és elavult mentés. Chromium: javítás, Mégse, ürítés, számlacsere és eltávolítás. |
| AC-11 | `LifecycleTest` és korábbi regresszió: User/User/Admin profil- és számlaizoláció; tiltott ID/mező/fájl. `InvitationMigrationTest`: régi fiók, profil, munkamenet és meghívó frissítés után használható. |
| AC-12 | Chromium 360 és 1280 px: szerep szerinti menü, aktuális link, fókusz, címkék, billentyűvel bejárható műveletek és ellenőrzött oldalszélesség; a kitakart fióklisták és mobil törlési nézet vizuálisan is ellenőrizve. |
| AC-13 | Teljes Django-regresszió és Chromium: telepítés, belépés/kilépés, konfiguráció és újraindítás, két meghívási út, azonnali belépés és linkvédelem; láblécben az egyetlen konfigurált verzió egyszer jelenik meg. |

## Visszalépés és fennmaradó kockázatok

- A próba ténylegesen a `b6c8b5d` alkalmazással létrehozott külön szintetikus
  adatbázis másolatát frissítette. A külön, változatlan mentést az eredeti
  kóddal indítva is próbálta: régi belépés, munkamenet, profil és link elérhető.
  Nem adatlevágó visszamigrálás a visszaút, és nem állítja vissza a felhasználó
  által végleg törölt adatokat.
- Egyetlen helyi folyamat osztozik a forgó naplón. Többfolyamatos üzem,
  külső webszerver saját naplói, éles kézbesítés és adatmegőrzés külön döntés.
  Az Admin-számlálás és a linkbeváltás SQLite-on igazolt; a helyi
  levélbefogás közben tartjuk az írási foglalást, hogy íráshibánál visszagörgethető
  legyen a link. Külső levelezéssel ezt az eljárást nem teszteltük.
- A Chromium-próba nem igazol egyéb böngészőt vagy fizikai mobiltelefont.
  A számlasor hozzáadása a helyi JavaScriptet, mentése a szerver validálását
  használja; JavaScript nélkül a kirajzolt üres sor használható.
- A független ellenőr ismételje meg a naplókorrelációt, szivárgáspróbát,
  a párhuzamos Admin-műveletet és beváltást, a törlési visszagörgetést, valamint
  a mobil ellenőrzést. Vizsgálja a régi tesztek új elvárásait: válasz-összehasonlítás
  az egyedi ID eltávolítása után, idegen profil-paraméterhez 400, nyilvános
  levélhibánál egységes nyugta, régi séma historikus modellel.
- Nem történt push, merge, telepítés, külső levél vagy valódi adathasználat;
  a `local_start.sh`, a meglévő SQLite és a meglévő levéltár nem része a változásnak.

## Felülvizsgálati javítások átadása – 2026-12-31

A [független jelentés](MAIR-004-review-report.md) rögzített változata:
`7da429da9d1f53ff44e24f715f1d80adf585225e`. Javító kódcommit:
`a1221b37cd65df6c772c2526ea026eaa9c523934` (`dev/mair-round1`).
A MAIR-004 v1.0, a termékterv és az eredeti követelményalap változatlan;
a táblázat a felülvizsgálat nyitott megállapításaira ad új bizonyítékot.

| Megállapítás | Javítás és igazolás |
|---|---|
| F-01 / AC-08 | A konfigurációmentés első tranzakciós művelete az írási foglalás. A mentés előtt az alkalmazás újból ellenőrzi a fiók azonosítóját, aktív Admin-szerepét és a kéréskor beolvasott fiókverziót. A kétkapcsolatos regresszióban a lefokozott, illetve a lefokozás után visszaemelt Admin függő kérése is 403-at kap, és a konfiguráció megmarad. Egy friss, jogosult mentés sikeres. |
| F-02 / AC-12 | A mentett profil bankszámlalistája a listaelemben tördeli a hosszú értéket. Valódi mentés után a teljes, 34 karakteres szintetikus értéket mutatja a Chromium 360 és 1280 px-en; sem az elem, sem az oldal nem görgethető vízszintesen. A mobilkártyát kitakart képen is szemléztem. |
| F-03 / AC-01, AC-02 | Hiányzó telepítőkód esetén a meglévő magyar üzenet és a 200-as válasz megmarad; az azonosító az oldal, az `X-Error-ID` fejléc és a `hiányzó_telepítőkód` okú naplóesemény között egyezik, GET és POST esetén is. A beküldött kódjel nincs a válaszban vagy a naplóban; fiók nem jön létre. |

A [kitakart összesítő](../evidence/MAIR-004/ellenorzes.md#felülvizsgálati-javítások-ellenőrzése--2026-12-31)
tartalmazza a futtatási parancsokat és eredményeket. Nincs új migráció,
függőség, konfigurációs követelmény vagy verzióváltás. A fejlesztői ellenőrzés
sikeres; következő lépés a független felülvizsgálat, nem telepítés vagy átvétel.
Nem történt push, merge, telepítés vagy külső levélküldés. Csak szintetikus
adatokat használtam; a meglévő SQLite és a `local_start.sh` változatlan.
