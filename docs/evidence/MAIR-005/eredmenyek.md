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
