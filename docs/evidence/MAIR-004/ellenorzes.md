# MAIR-004 — kitakart ellenőrzési összesítő

- **Kód:** `e18a2f431055a0ba8d803d4f7cf979825128c14d`, `dev/mair-round1`.
- **Környezet:** Python 3.13.5, Django 5.2.20, Chromium 156.0.8078.159.
  Minden próba csak helyi szintetikus fiókokkal, külön SQLite-, levél- és naplóhellyel
  futott. Mindkét böngészőszélesség saját telepítőkódot és titkot kapott.
- **Üres SQLite:** `python manage.py migrate --noinput` — minden migráció sikerült.
- **Rendszer:** `python manage.py check` — 0 probléma.
- **Migrációs teljesség:** `python manage.py makemigrations --check --dry-run` —
  nincs új migrációt igénylő eltérés.
- **Django:** `python manage.py test` — 40/40 sikerült. Külön SQLite-kapcsolatokkal
  igazolt Admin-ütközés, párhuzamos egyszeri beváltás és párhuzamos profilrögzítés.
  A korábbi alkalmazással létrehozott külön másolaton a frissítés és a korábbi
  kód + változatlan adatbázis visszaállítása is sikerült.
- **Chromium:** a README szerinti `browser_check.py` — 360 és 1280 képponton
  sikeres. A teljes korábbi út mellett mindkét reaktiválási út, visszaállítás,
  szerepváltás, törlés és megszakítás, valamennyi opcionális mező két számlasorral
  az első mentéskor, javítható mezőhiba, 404 és alacsony szintű HTTP-hibajelzés.
- **Szemle:** a kitakart mobil és asztali fióklistán, valamint a mobil törlési lapon
  az aktuális menü, az olvasható műveletek és a Mégse és a véglegesítés elkülönülése
  ellenőrizve. Oldalszélesség, címkék és billentyűfókusz: a szkript mindkét méreten ellenőrzi.

Ez a jegyzék szándékosan nem közöl nyers naplókonzolt, képernyőképet, azonosítót,
levéltartalmat, linket, adatbázist, űrlapértéket vagy titkot. Az elfogadási pontok
részletei a [fejlesztői átadásban](../../tasks/MAIR-004-builder-handoff.md) találhatók.

## Felülvizsgálati javítások ellenőrzése – 2026-12-31

- **Kód:** `a1221b37cd65df6c772c2526ea026eaa9c523934`, `dev/mair-round1`.
- **Környezet:** Python 3.13.5, Django 5.2.20, Chromium 156.0.8078.159.
  Ideiglenes fájlalapú SQLite, helyi levélbefogó és külön helyi napló;
  szintetikus fiókok és friss, futásonként elkülönített titkok.
- **Migráció és rendszer:** `.venv/bin/python manage.py migrate --noinput`,
  `.venv/bin/python manage.py check`, `.venv/bin/python manage.py makemigrations --check --dry-run` —
  sikeres üres migráció, 0 rendszerhiba, nincs új migráció.
- **Django:** `.venv/bin/python manage.py test -v2` — 42/42 sikeres (52,908 s).
  F-01: `ParallelTest.test_ac08_configuration_rechecks_admin_and_version_after_validation`
  külön SQLite-kapcsolatokon, valódi szerepváltással igazolja a 403-at,
  a változatlan beállítást és a friss Admin-kérés sikerét.
  F-03: `DiagnosticsTest.test_ac01_missing_setup_code_correlates_without_exposing_code`
  ellenőrzi a fejléc, HTML és napló egyezését, az okkódot és a kódjel kizárását.
- **Chromium:** `.venv/bin/python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$D/images"` —
  a teljes alkalmazásút 360 és 1280 px-en sikeres. F-02: a szkript éles
  kiszolgálás helyett helyi próbapéldányban menti a 34 karakteres szintetikus
  számlaszámot, a mentett nézetben ellenőrzi a teljes szöveget,
  a listaelem görgetési szélességét és a dokumentumszélességet.
  A kitakart 360 px-es képen a számlalista a kártyán belül marad.
- **Változatlanság:** a meglévő SQLite és a `local_start.sh` inode-ja,
  mérete és módosítási ideje a futás előtt és után megegyezett.
  A rögzített feladat, termékterv, eredeti jelentés és követelményfájl nem változott.

A repositoryba csak a szöveges összesítő került; nincs nyers napló,
képernyőkép, adatbázis, hibaazonosító, levél, link vagy titok. Más
böngészőt, fizikai telefont, éles kiszolgálást és külső levelezést nem próbáltam.
