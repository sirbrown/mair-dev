# MAIR-001 v1.0 – Független felülvizsgálat, 2026-12-27

**Megfelelt a következő kapuhoz (Pass for next gate).** AC1–AC6 megfelelt. R1 lezárva, nincs nyitott akadály. Következő lépés: projektgazdai átvétel, nem éles kiadás.

- Ág: dev/mair-round1. Implementáció: `c101caacae5b57b27639a01d9c4e3c831706c2d9`; [átadás](MAIR-001-builder-handoff.md): `25cc5e78b32a89e54d98d49032def791a3d29ec8` (csak az átadás szövege).
- [MAIR-B01 v1.0](../product/brief.md), [MAIR-001 v1.0](MAIR-001.md): `c804bfc7c93f96d0fcdc02c6535ef8438e8349c2`. [REQ-001/002/008](../product/requirements.md): `e9849f7b038a7a11d216648b216838c3a5fa183d`. A forrás és az elfogadási feltételek nem változtak a megadott alapokhoz képest. Csak az első helyi szeletet vizsgáltam.

## MAIR-001-R1 – Közepes, AC4 – lezárva

A korábbi jelentésben (`869e441`) az U+00A0 menthető volt. A javítás csak a [mező mintáját](../../gazda/forms.py#L85) és a [regressziós tesztet](../../gazda/tests/test_journey.py#L169) érinti. A Python Unicode szóközosztályát explicit felsorolás váltotta fel. Migráció nem szükséges.

Független kontroll: a [PostalCodeType mintáját](../NAVOnlineSzamla/OSA%20Schemas_v3/common.xsd#L367) közvetlenül a sémából olvastam ki (libxml2 xmlRegexpCompile/xmlRegexpExec). Friss adatbázison mintánként külön profil nélküli Adminnal, CSRF-ellenőrzéssel GET, majd tokenes POST /profil/ következett, PROFILE_A adatokkal, az irányítószám A és 1 karaktere közé illesztett alábbi jelekkel:

- U+00A0, U+202F, U+2003: a séma mintája elutasította; HTTP 200, magyar irányítószámhiba, az adott tulajdonosnak nulla profil.
- Tab, LF, CR, U+0020 és kötőjel: a minta elfogadta; HTTP 302, mind az öt érték karakterhelyesen visszaolvasható az adatbázisból.

## Eredmények

| AC | Minősítés | Saját futás és kódvizsgálat |
|---|---|---|
| AC1 | Megfelelt | Üres kapu, hibás/hiányzó kód és hibás adatok, visszagörgetés. Két szinkronizált érvényes kérés külön fájlalapú SQLite-kapcsolatokon: 302 + 404, egy foglalás és egy Admin. Az első írás a foglalás, közös tranzakcióban a fiókkal. Újraindítás után GET/POST 404. |
| AC2 | Megfelelt | Két űrlap, 7/8 karakter, hiányok, eltérés, email, duplikáció és szerepkorlát; hamis szerep 400, User GET/POST 403. Admin marad belépve. |
| AC3 | Megfelelt | Vendégkapu, hibás és sikeres belépés, CSRF, no-store, GET kilépés 405, POST után régi süti elutasítva. |
| AC4 | Megfelelt | A tíz külön hiány, tesztelt határok, vezető nullák, ismételt mentés 409 és újrabelépés sikeres; R1 összes kontrollja sikeres. |
| AC5 | Megfelelt | Két munkamenet, második üres űrlap. Mindkét irányban idegen útvonal 404, lekérdezésre saját adat, ismétlés 409, hamis tulajdonos/szerep 400. Idegen név és adóazonosító nincs a válaszokban; mindkét teljes rekord változatlan. |
| AC6 | Megfelelt | Chromium 360×900 és 1280×900: magyar feliratok, címkék, Tab/Enter, fókusz, látható hibák, nincs vízszintes túlfutás. PBKDF2-hash; a vizsgált titkok nem jelentek meg a hibás űrlapokon vagy a szervernaplóban. |

A migrált SQLite sqlite_master táblájában ellenőriztem: singleton elsődleges kulcs és CHECK (=1), email UNIQUE és egyedi LOWER index, szerep CHECK, owner_id NOT NULL UNIQUE és idegen kulcs. A tesztek a második foglalási kulcsot, a duplikált e-mailt és a hiányzó/ismételt tulajdonost közvetlenül is elutasíttatták az adatbázissal.

## Ismétlés és korlátok

Helyi aarch64, meglévő .venv, Python 3.13.5, Django 5.2.20, SQLite 3.46.1, Playwright 1.66.1, headless Chromium 156.0.8078.159, 127.0.0.1. Generált MAIR_SECRET_KEY, új ideiglenes MAIR_DB_PATH, csak szintetikus minták. Az ideiglenes adatbázisok, képek és naplók a munkafán kívül készültek.

- `python manage.py migrate`, `python manage.py check`, `python manage.py makemigrations --check --dry-run`: siker, 0 jelzés, nincs változás.
- `python manage.py test -v2`: 7/7. Külön `python manage.py test gazda.tests.test_journey.SetupRaceTest gazda.tests.test_journey.JourneyTest.test_ac5_bidirectional_isolation -v2`: 2/2.
- `python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$out/browser"`: mindkét szélességen siker, külön adatbázisokkal és szerver-újraindítással.
- A böngészős eredmény automatizált, nem kézi vizuális audit. Fizikai telefon, más böngésző, külső CI és éles környezet nem volt vizsgálva. Nem kiadási engedély.
