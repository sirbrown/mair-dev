# MAIR-005 — ellenőrzési eredmények

**Kód:** `e49ce60f3b92affcdb86e8306f6187b5b368a8b9` · **2026-12-31** · Raspberry Pi 5 Model B Rev 1.1, Linux/aarch64, Python 3.13.5, Chromium 156.0.8078.159.

Minden próba saját szintetikus fiókkal és munkafüzettel, külön ideiglenes
SQLite-adatbázissal, titokkal, telepítőkóddal, helyi levélbefogóval és naplóval
futott. A NAV-mintából csak a lapnevek és az oszlopcímek szerkezete került
ellenőrzésre, éles adatsor nem szerepelt a próbákban.

## Eredmények

| Parancs | Eredmény |
|---|---|
| `python -m pip check` | Siker; nincs hibás függőség. |
| `python manage.py migrate --noinput` | Siker; additív `gazda.0004`. |
| `python manage.py check` | Siker; 0 probléma. |
| `python manage.py makemigrations --check --dry-run` | Siker; nincs eltérés. |
| `python manage.py test` | 54 sikeres teszt, 0 hiba, 59,702 s. |
| `python scripts/browser_check.py` | Korábbi folyamatok: siker 360 és 1280 képponton. |
| `python scripts/browser_check_mair005.py` | Új folyamatok: siker 360 és 1280 képponton. |
| `bash scripts/mair005_migration_check.sh` | Üres és `f9d5a67` alapú SQLite: siker. A korábbi fiók és profil mezőről mezőre változatlan. A frissítés előtti másolat a korábbi kóddal ismét működik, visszamigrálás nélkül. |
| `python scripts/mair005_benchmark.py` | 500 számlafejléc, 50 000 tétel, 1 partner; az ellenőrzött darabszámok egyeztek. |

## Terhelésmérés — egy szintetikus fájl

| Mérőszám | Érték |
|---|---:|
| Forrás XLSX | 989 191 bájt |
| Archívumellenőrzés és mentés | 5,176 s |
| Import olvasás és validálás | 10,508 s |
| Atomi importírás | 9,879 s |
| Teljes import archívumfeltöltés nélkül | 20,387 s |
| Csúcs RSS, teljes folyamat, Linux | 122,9 MiB |
| SQLite állomány archívummal együtt | 7,0 MiB |

Egy helyi mérés, nem SLA: a mérőszkript archívumellenőrzést és adatbázis-írást mér,
nem méri a HTTP-s átvitel idejét. A sorhatárt elérő mintában az opcionális
tételmezők többsége üres, hogy a ZIP-korlát külön ne lépjen működésbe.

## Chromium képek

| Felület | 360 px | 1280 px |
|---|---|---|
| Lokalizált importhiba, kitakart hibaazonosító | [mobil](import-hiba-360.png) | [asztali](import-hiba-1280.png) |
| Számlarészlet és saját görgetésű tételtábla | [mobil](szamlareszlet-360.png) | [asztali](szamlareszlet-1280.png) |
| Tételszöveg-keresés és számlalista | [mobil](szamlakereses-360.png) | [asztali](szamlakereses-1280.png) |

A képek kizárólag helyi, szintetikus nézeteket ábrázolnak. Nem tartalmaznak
eredeti fájlt, adatbázist, nyers naplót vagy hitelesítő adatot.

## Javítási ellenőrzés

**Kód:** `d91467372fe405a03cdec107fc1eba1ff33efc51`. Helyi Linux, Python 3.13.5, Django 5.2.20, openpyxl 3.1.5, SQLite, Chromium 156.0.8078.159. Friss virtuális környezet a két requirements-fájlból; ideiglenes SQLite, helyi levélkönyvtár és napló, futásonként elkülönített beállítások. Minden próba saját szintetikus mintát használt.

| Parancs | Eredmény |
|---|---|
| `python -m pip check` | Siker, nincs hibás függőség. |
| `python manage.py migrate --noinput` · `python manage.py check` · `python manage.py makemigrations --check --dry-run` | Siker; meglévő séma, nincs új migráció vagy rendszerellenőrzési hiba. |
| `python manage.py test` | 57 sikeres teszt, 0 hiba, 84,142 s. Az első futás jelezte a hibaválaszok státuszának téves tesztelvárását és a rendezési mintában lévő kisbetűs eladói irányítószámot; korrigált státuszelvárással és érvényes szintetikus irányítószámmal futott újra. A 74 mező rendezési ellenőrzése változatlan. |
| `python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$(mktemp -d)"` | Korábbi folyamatok: siker 360 és 1280 képponton. |
| `python scripts/browser_check_mair005.py --chromium "$(command -v chromium)" --output "$(mktemp -d)"` | MAIR-005: siker 360 és 1280 képponton. A K-01 esetben együtt látható a sikeres import és a tételsorjelzés; a gépi partner módosítás nélküli mentése sikeres. |
| `bash scripts/mair005_migration_check.sh` | Siker üres és korábbi szintetikus SQLite-tal. A korábbi fiók és profil mezőről mezőre változatlan. A frissítés előtti másolat a korábbi kóddal visszamigrálás nélkül működik. |
| `python scripts/mair005_benchmark.py` | Siker: 500 fejléc, 50 000 tétel, 1 partner, 0 vevőjelzés. |

A terheléspróbában a tételvevő a profilhoz illeszkedik. A szintetikus XLSX 1 204 875 bájt. A többi próba mellett futtatott egyetlen mérés: archiválás 16,642 s; olvasás és validálás 36,748 s; írási tranzakció 27,810 s; teljes import 64,558 s; csúcs RSS 125,0 MiB; SQLite archívummal együtt 7,6 MiB. Nem izolált teljesítmény-összehasonlítás és nem SLA.

**K-01, sikeres import + lokalizált tételfigyelmeztetés:** [mobil, 360 px](import-tetel-figyelmeztetes-360.png) · [asztali, 1280 px](import-tetel-figyelmeztetes-1280.png). A képek szintetikus, helyi tesztoldalakról származnak. Nincs csatolt munkafüzet, adatbázis, nyers napló vagy hitelesítő adat.
