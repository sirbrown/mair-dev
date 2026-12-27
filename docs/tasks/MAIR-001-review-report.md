# MAIR-001 v1.0 – Független felülvizsgálat, 2026-12-27

**Javítás szükséges (Changes requested).** AC4: a szerver a hivatkozott XSD szerint érvénytelen irányítószámot is véglegesen ment. A párhuzamos regisztráció és a kétirányú profilizoláció megfelelt.

- Ág: dev/mair-round1. Implementáció: `4301ea43673b266352b87f4791ba260d91811146`; [átadás](MAIR-001-builder-handoff.md): `7922e0174ec720d24730e5a7c831588edc49b3b7` (csak dokumentáció és bizonyíték).
- [MAIR-B01 v1.0](../product/brief.md), [MAIR-001 v1.0](MAIR-001.md): `c804bfc7c93f96d0fcdc02c6535ef8438e8349c2`. [REQ-001/002/008](../product/requirements.md): `e9849f7b038a7a11d216648b216838c3a5fa183d`. A forrás és az elfogadási feltételek nem változtak a megadott alapokhoz képest. Csak az első helyi szeletet vizsgáltam.

## MAIR-001-R1 – Közepes, AC4 – nem törő szóköz az irányítószámban

[forms.py:83–85](../../gazda/forms.py#L83) Python-regexében a Unicode `\s` több karaktert fogad el, mint a [PostalCodeType](../NAVOnlineSzamla/OSA%20Schemas_v3/common.xsd#L367) azonos jelölése.

1. Friss adatbázison profil nélküli Adminnal, CSRF-ellenőrzéssel: GET /profil/, majd érvényes tokennel POST ugyanoda a [tesztmintával](../../gazda/tests/test_journey.py): `PROFILE_A | {"postal_code": "A\u00a01"}` (középen U+00A0).
2. Várt: magyar mezőhiba, nulla profil. Tényleges: HTTP 302, az egyetlen profilból visszaolvasva `'A\xa01'`. A bemásolt hibás érték a felületen utólag nem javítható.
3. Független kontroll: a common.xsd memóriában betöltött példányában PostalCodeType típusú TestZip gyökérelemmel a libxml2 mintahibát jelzett erre az értékre. Az `A 1` (U+0020) és az `A-1` a sémán és az űrlapon is átment.

**Fejlesztő:** a belső karakterosztályban a szóközféléket az XSD négy karakterére korlátozza (U+0020, tab, LF, CR). Adjon hozzá mentést is ellenőrző negatív regressziós próbát U+00A0-val, tartsa meg a pozitív kontrollokat. Új SHA-n ismételt AC4- és regressziós ellenőrzés szükséges.

## Eredmények

| AC | Minősítés | Saját futás és kódvizsgálat |
|---|---|---|
| AC1 | Megfelelt | Üres kapu, hibás/hiányzó kód és hibás adatok, visszagörgetés. Két szinkronizált érvényes kérés külön fájlalapú SQLite-kapcsolatokon: 302 + 404, egy foglalás és egy Admin. Az első írás a foglalás, közös tranzakcióban a fiókkal. Újraindítás után GET/POST 404. |
| AC2 | Megfelelt | Két űrlap, 7/8 karakter, hiányok, eltérés, email, duplikáció és szerepkorlát; hamis szerep 400, User GET/POST 403. Admin marad belépve. |
| AC3 | Megfelelt | Vendégkapu, hibás és sikeres belépés, CSRF, no-store, GET kilépés 405, POST után régi süti elutasítva. |
| AC4 | Nem felelt meg | A tíz külön hiány, tesztelt határok, vezető nullák, ismételt mentés 409 és újrabelépés sikeres; R1 külön ellenpélda. |
| AC5 | Megfelelt | Két munkamenet, második üres űrlap. Mindkét irányban idegen útvonal 404, lekérdezésre saját adat, ismétlés 409, hamis tulajdonos/szerep 400. Idegen név és adóazonosító nincs a válaszokban; mindkét teljes rekord változatlan. |
| AC6 | Megfelelt | Chromium 360×900 és 1280×900: magyar feliratok, címkék, Tab/Enter, fókusz, látható hibák, nincs vízszintes túlfutás. PBKDF2-hash; a vizsgált titkok nem jelentek meg a hibás űrlapokon vagy a szervernaplóban. |

A migrált SQLite sqlite_master táblájában ellenőriztem: singleton elsődleges kulcs és CHECK (=1), email UNIQUE és egyedi LOWER index, szerep CHECK, owner_id NOT NULL UNIQUE és idegen kulcs. A tesztek a második foglalási kulcsot, a duplikált e-mailt és a hiányzó/ismételt tulajdonost közvetlenül is elutasíttatták az adatbázissal.

## Ismétlés és korlátok

Helyi aarch64, meglévő .venv, Python 3.13.5, Django 5.2.20, SQLite 3.46.1, Playwright 1.66.1, headless Chromium 156.0.8078.159, 127.0.0.1. Generált MAIR_SECRET_KEY, új ideiglenes MAIR_DB_PATH, csak szintetikus minták. Az ideiglenes adatbázisok, képek és naplók a munkafán kívül készültek.

- `python manage.py migrate`, `python manage.py check`, `python manage.py makemigrations --check --dry-run`: siker, 0 jelzés, nincs változás.
- `python manage.py test -v2`: 6/6. Külön `python manage.py test gazda.tests.test_journey.SetupRaceTest gazda.tests.test_journey.JourneyTest.test_ac5_bidirectional_isolation -v2`: 2/2.
- `python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$out/browser"`: mindkét szélességen siker, külön adatbázisokkal és szerver-újraindítással.
- A böngészős eredmény automatizált, nem kézi vizuális audit. Fizikai telefon, más böngésző, külső CI és éles környezet nem volt vizsgálva. Nem kiadási engedély.
