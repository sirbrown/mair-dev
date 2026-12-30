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
