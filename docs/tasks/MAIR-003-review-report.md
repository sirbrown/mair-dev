# MAIR-003 – Vendégregisztráció és azonnali belépés – független felülvizsgálat

- **Döntés: Pass for next gate – továbbadható emberi átvételre.**
- **Alap:** [feladat v1.0](MAIR-003.md) és [termékterv v1.0](../product/brief-MAIR-003.md) @ `d43b92cd460bedb2ff1763842e751b72de9f4d77`; az átadásig változatlanok. Követelmény: `b8a1cfd18b11de3412105d7684c573ea0d558bcb:docs/product/requirements.md`.
- **Vizsgált kód:** dev/mair-round1 @ `3bdb75fe5218c28094be2ee8def7a593f20fb96a`. [Átadás](MAIR-003-builder-handoff.md) és [összesítő](../evidence/MAIR-003/ellenorzes.md) @ `b9d2fef787d111eb3b89e8cc53778c5f3ef362f0` (csak dokumentáció).
- **Ellenőr:** web-reviewer, 2026-12-30.
- **Környezet:** elkülönített helyi Git-munkafa, Python 3.13.5, Django 5.2.20, fájlalapú SQLite, headless Chromium 156.0.8078.159, 360×900 és 1280×900. Új kulcs, telepítői kód, ideiglenes adatbázisok és helyi levélkönyvtárak, kizárólag mesterséges adatok.

## Döntési összefoglaló

Mindkét úton az első jelszó mentésekor jött létre a User, és újabb jelszókérés nélkül megnyílt a saját profilja. Külön párhuzamos próbában ugyanaz a link csak egy munkamenetet adott. Nem találtam blokkoló eltérést. A következő lépés a terméktulajdonosi átvétel; ez nem összeolvasztási vagy telepítési engedély.

A követelményváltozások közül a REQ-002-03 vendégkivételét, a REQ-001-07 azonnali belépését és a REQ-001-08 tesztverzióját vizsgáltam. A REQ-003-03 hiányzó Excel-értékeinek kezelése a terv szerint külön feladat. A változás nem érint sémát vagy függőséget.

## Elfogadási feltételek

| Feltétel | Állapot | Független bizonyíték | Hiba |
|---|---|---|---|
| AC-01 | Igazolt | Django és Chromium: mindhárom vendégút a telepítőre irányít. Hibás kód: nulla fiók; helyes: egy Admin, utána a telepítő 404. | — |
| AC-02 | Igazolt | Tab és Enter oda-vissza, 3 px fókuszkeret, címkézett név és e-mail, küldés, visszalépés. Üres, hosszú és hibás bemenetnél mezőhiba és aria-invalid, nincs új levél vagy fiók. Egyik szélességen sincs vízszintes túlcsordulás. | — |
| AC-03 | Igazolt | 0700 könyvtár, egy levél normalizált címre, 127.0.0.1 és a kérés portja; még nincs új fiók, profil vagy belépés. Írás után kiváltott OSError: visszagörgetés, régi link 400, ismétlés után az új 200. | — |
| AC-04 | Igazolt | Foglalt Admin és User, szóköz és kis-/nagybetű, ismétlés, mindkét sorrend és két SQLite-kapcsolat: egy élő rekord és levél címenként, változatlan eredeti név és határidő. Azonos 302 és egyszeri nyugta; Adminnak konkrét hiba. | — |
| AC-05 | Igazolt | Mindkét indításnál 24→1 óra csak az új linkre hat. Szabályozott órával a határ előtt 1 µs-mal 200, a határon és utána 400. Újrakiadás után a régi link 400. | — |
| AC-06 | Igazolt | GET és négy jelszóhiba nem fogyaszt; üresen újrarajzolt jelszómezők. Hibás, csonka, használt vagy közben lejáró link nem léptet be. A tranzakción belüli lejárat is megállítja a mentést. Külön versenypróba lent. | — |
| AC-07 | Igazolt | Két külön címzetti böngészőkörnyezet: POST 302 → / → /profil/, saját üres profil. Ellenőrizhető jelszókivonat, kijelentkezés után link 400, rendes belépés sikeres. | — |
| AC-08 | Igazolt | Bejelentkezve GET/POST → /, változatlan fiók, kilépés után beváltható link. CSRF nélkül 403, plusz mező vagy fájl 400, tiltott metódus 405. no-store, beváltásnál no-referrer, kitakart napló és egységes hibaoldal. | — |
| AC-09 | Igazolt | Vendég a három védett útról belépésre kerül, User az Admin-utakon 403-at kap. Két saját profil mentve és újraolvasva, idegen azonosítóval sem változik a másik rekord. Admin meghív, konfigurál, a mentés újraindítást túlél. | — |
| AC-10 | Igazolt | mair/settings.py:11 → gazda/context_processors.py:5 → base.html; beállításcserés próba és Chromium: egyetlen verzió a láblécben, alapból 0.1.1-dev. A régi tesztek megmaradtak, a sikerág az új munkamenetet ellenőrzi. | — |

## Megállapítások

Nincs igazolt, javítást igénylő eltérés. A korábbi [MAIR-002 R1](MAIR-002-review-report.md) nem blokkoló naplózási kockázata változatlan: a mair/settings.py végén a három Django-naplózó a meghívástól független hibákat is elnémítja. Élesítés előtt a fejlesztő biztosítson érzékeny adat nélküli hibajelzést.

## Elvégzett ellenőrzések

Az átadás szerinti ideiglenes környezettel, a kódcommiton:

| Parancs vagy próba | Eredmény |
|---|---|
| `git diff --check d43b92c 3bdb75f`, a teljes változás és az átadási bizonyíték szemléje | Tiszta; nincs utólagos AC-módosítás. |
| `python manage.py migrate --noinput -v0`; `python manage.py check`; `python manage.py makemigrations --check --dry-run` | Siker, 0 rendszerhiba, nincs hiányzó migráció. |
| `python manage.py test` | 27/27 sikeres, 22,988 s. |
| `python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$browser_output"` | Mindkét szélességen siker, külön friss adatbázisokon. |
| Külön Django-próba friss migrált SQLite-on, helyi fájlos levéllel | Két CSRF-ellenőrzött kliens ugyanarra a címre eltérő nevet küldött: egy fájl, az első név maradt. A link GET-je után két külön kliens Barrier(2) szinkronizálással egyszerre küldött érvényes POST-ot. Az egyik 302 → / és profil 200; a másik 400, nincs belépés, profil 302. Végül egy User, nulla függő meghívás. |

## Határok és további teendők

Az ideiglenes munkafát, adatokat és képernyőképeket eltávolítottam. Nem vizsgáltam más böngészőt, fizikai telefont, külső levélkézbesítést, proxynaplót vagy éles rendszert. A nyilvános használat előtti visszaélés-korlátozásról, kézbesítésről és adatmegőrzésről külön tulajdonosi döntés szükséges. A döntés csak a fenti kódverzióra érvényes.
