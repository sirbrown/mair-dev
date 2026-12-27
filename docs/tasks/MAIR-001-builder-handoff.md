# Fejlesztői átadás — MAIR-001: első Admin, User és két elkülönített gazdálkodói profil

- **Státusz:** az AC4 javítása független újrafelülvizsgálatra kész; még nincs jóváhagyva.
- **Szerződés:** [MAIR-001 v1.0](MAIR-001.md), [MAIR-B01 v1.0](../product/brief.md); tervezői alap: `c804bfc7c93f96d0fcdc02c6535ef8438e8349c2`; követelményforrás: `e9849f7b038a7a11d216648b216838c3a5fa183d`.
- **Implementáció:** `c101caacae5b57b27639a01d9c4e3c831706c2d9` (AC4 javítás), `dev/mair-round1`, helyi `/home/tibi/Projects/mair-round1`. Nincs PR, push, merge vagy telepítés.
- **Környezet:** Raspberry Pi 5 Model B Rev 1.1, aarch64; Python 3.13.5, Django 5.2.20 LTS, fájlalapú SQLite, Chromium 156.0.8078.159 (headless), Playwright 1.66.1, helyi HTTP (`127.0.0.1`).

## Felhasználói eredmény

Az első Admin egyszeri telepítői kóddal létrehozza saját fiókját, belép, majd felvesz egy Usert. Az Admin és a User a saját munkamenetében kitölti a tízmezős gazdálkodói profilját; mentés után a saját adatokat olvassa vissza, akár újbóli belépés után is. Magyar feliratok és mezőhibák, reszponzív űrlapok, egyedi terepgrafika, szerveroldali szerepkorlát, POST-os kijelentkezés. Nincs hatókörváltoztatás.

## Módosult részek

- [Futtatás és reprodukció](../../README.md), `requirements.txt`, külön böngészős tesztfüggőség, `.gitignore`.
- [Első migráció](../../gazda/migrations/0001_initial.py), [modellek](../../gazda/models.py), [nézetek](../../gazda/views.py), [belépési kapu](../../gazda/middleware.py), [űrlapok](../../gazda/forms.py), [konfiguráció](../../mair/settings.py).
- `gazda/templates/gazda/` és `gazda/static/gazda/site.css`: egyetlen magyar, helyben kiszolgált UI, külső betűtípus/szkript nélkül.
- [Django próbák](../../gazda/tests/test_journey.py) és [böngészős próba](../../scripts/browser_check.py).

A [független felülvizsgálat](MAIR-001-review-report.md) MAIR-001-R1 megállapítására az irányítószám belső karakterosztálya csak az XSD négy szóközjelét (U+0020, tab, LF, CR) fogadja el. A CSRF-ellenőrzött új regressziós próba U+00A0 esetén magyar mezőhibát és üres profiltáblát igazol, majd ugyanabban a munkamenetben az `A 1` érték sikeres mentését. A meglévő `A-1` pozitív kontroll változatlan.

## Elfogadási bizonyíték

| Azonosító | Eredmény | Bizonyíték |
| --- | --- | --- |
| AC1 | Megfelelt | `test_ac1_gate_and_rollback`: vendégkapu, konfigurálatlan/hibás/hiányzó kód, hibás űrlap, sikertelen mentés visszagörgetése, nincs fiók; utána egyszeri siker. `SetupRaceTest`: két, érvényesített párhuzamos POST, 302 + 404, egy foglalás és egy Admin, nincs 500. A Chromium-próba valódi kiszolgáló-újraindítás után (telepítői kód nélkül) GET/POST 404-et igazolt. |
| AC2 | Megfelelt | `test_ac2_both_forms_share_server_validation_and_create_fixed_roles`: mindkét űrlapon hiány, eltérés, 7/8 karakter, szám/nagybetű, hibás e-mail; kisbetűs és egyedi tárolás, közvetlen DB-duplikátum tiltása, hamis szerep 400, User GET/POST 403. Böngészőben Admin marad és látszik a siker. |
| AC3 | Megfelelt | `test_ac3_access_login_csrf_logout_and_session_replay`: vendégkorlát, mindkét szerep hibás és sikeres belépése, CSRF, `no-store`, GET nem léptet ki, régi süti nem használható. A böngésző a kilépés/újrabelépés útját mindkét szereppel ismétli. |
| AC4 | Fejlesztői újrateszt sikeres | `test_ac4_postal_code_rejects_nonbreaking_space_without_saving`: U+00A0 elutasítva, nincs mentés; közönséges szóközzel a javított adat menthető. `test_ac4_required_bounds_read_only_and_persistence`: mind a tíz mező külön hiánya és hibás határértékei; érvényes min./max. minták, vezető nullák, automatikus HTML-escape, ismételt mentés 409 és újrabelépés; tulajdonos-adatbáziskorlátok. |
| AC5 | Megfelelt | `test_ac5_bidirectional_isolation` és a teljes Chromium-út: Admin mentés után a másik munkamenetben üres űrlap, mindkét irányban idegen útvonal, lekérdezési paraméter és hamis POST. A választestek nem tartalmazták az idegen mintanevet vagy adóazonosítót, az ellenőrzés előtt/után a két teljes SQLite-rekord egyezett. |
| AC6 | Megfelelt | Teljes út 360 × 900 és 1280 × 900 viewporton, csak szintetikus adatokkal. Magyar `lang` és feliratok, minden látható mező címkézett, Tab/Enter és fókuszjel, látható mezőhiba, nincs vízszintes görgetés. Képi ellenőrzés: asztali beállítás és mobil mentett profil. Csak PBKDF2-hash tárolódott; a kód/jelszó nem jelent meg a hibás űrlapban, a kiszolgálónaplóban pedig a vizsgált titkok, adóazonosítók vagy nyers lekérdezési paraméterek. |

## AC4 javítás utáni újrateszt

A meglevő `.venv` környezettel, szintetikus adatokkal és külön ideiglenes adatbázisokkal. Az új regresszió javítás előtt elbukott: a tiltott értékkel profil jött létre.

| Parancs | Eredmény |
| --- | --- |
| `python manage.py migrate --noinput` | Siker, új ideiglenes adatbázison. |
| `python manage.py check`, `python manage.py makemigrations --check --dry-run` | Siker; 0 észrevétel, nincs migrációs eltérés. |
| `python manage.py test gazda.tests.test_journey.JourneyTest.test_ac4_postal_code_rejects_nonbreaking_space_without_saving gazda.tests.test_journey.JourneyTest.test_ac4_required_bounds_read_only_and_persistence -v2` | Siker; 2/2. |
| `python manage.py test -v2` | Siker; 7/7, benne az AC1 versenyhelyzet és az AC5 kétirányú profilizoláció. |
| `python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$out/browser"` | Siker; 360 × 900 és 1280 × 900, újraindítással. |

Az új futás helyi naplói: `/tmp/mair-ac4-retest.0X0Zef/django.log` és `/tmp/mair-ac4-retest.0X0Zef/browser.log`. Az alábbi repóban rögzített bizonyítékok az eredeti `4301ea43673b266352b87f4791ba260d91811146` implementációhoz tartoznak.

## Eredeti ellenőrzés

Friss Python 3.13 virtuális környezet a `mktemp -d` könyvtárában; telepítés a két requirements fájlból. A Django-parancsokhoz egy generált, nem rögzített `MAIR_SECRET_KEY` és új `MAIR_DB_PATH`; a tesztfuttató, valamint mindkét böngészőméret saját ideiglenes fájlalapú adatbázist használ. A böngészőpróba maga generálja a titkokat és indítja/leállítja a szervert.

| Parancs | Eredmény |
| --- | --- |
| `python manage.py migrate` | Siker; az első helyi migráció és a Django-függőségek lefutottak. |
| `python manage.py check` | Siker; 0 észrevétel. |
| `python manage.py makemigrations --check --dry-run` | Siker; nincs hiányzó migráció. |
| `python manage.py test` | Siker; 6/6. |
| `python manage.py test gazda.tests.test_journey.SetupRaceTest --verbosity 2` | Siker; a fájlalapú versenyhelyzet külön ismételve, 1/1. |
| `python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$out/browser"` | Siker; 360 és 1280 px, külön Admin/User böngészőkontextus és újraindítás. |

Naplók: [Django](../evidence/MAIR-001/django.log) · [böngésző](../evidence/MAIR-001/browser.log) · [360 px kiszolgáló](../evidence/MAIR-001/browser/360-server.log) · [1280 px kiszolgáló](../evidence/MAIR-001/browser/1280-server.log).

Képernyőképek szintetikus adatokkal: [360 px profilhiba](../evidence/MAIR-001/browser/360-04-profile-error.png) · [360 px mentett Admin-profil](../evidence/MAIR-001/browser/360-05-admin-profile.png) · [1280 px beállítás](../evidence/MAIR-001/browser/1280-01-setup.png) · [1280 px üres User-profil](../evidence/MAIR-001/browser/1280-06-user-empty.png) · [1280 px mentett User-profil](../evidence/MAIR-001/browser/1280-07-user-profile.png). A mappában mindkét szélességhez hét kép van.

## Reviewer fókusz, migráció és nyitott munka

- Ismételje meg a MAIR-001-R1/AC4 célzott próbáit az új implementációs SHA-n; a U+00A0 elutasításakor ne jöjjön létre profil, a közönséges szóköz és a kötőjel továbbra is legyen elfogadott. A javítás nem igényel migrációt.
- Ismételje meg a fájlalapú versenyhelyzetet és a kétirányú profilizolációt; külön vizsgálja a foglalás és az első Admin közös tranzakcióját, valamint az egyedi, kötelező profil-tulajdonost. Ellenőrizze, hogy a szerep nem ad hozzáférést idegen profilhoz.
- Az első migráció üres új adatbázisra készült; nem volt meglévő alkalmazásséma vagy konvertálandó adat. Helyi visszaállításhoz tartsa meg az eredeti adatbázist, és a régi kódverzióhoz külön adatbázisfájlt válasszon; ne alkalmazzon adatvesztéssel járó visszamigrálást vagy törlést.
- Nincs ismert elfogadási akadály vagy nyitott termékdöntés. A headless Chromium-próba nem fizikai telefonos vagy több-böngészős audit. Az ideiglenes kézi jelszóátadás és a helyi HTTP nem éles megoldás. Éles üzem nem volt része a feladatnak.
