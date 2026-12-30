# MAIR-003 — kitakart futási összesítő

- Kód: `3bdb75fe5218c28094be2ee8def7a593f20fb96a`.
- Környezet: Python 3.13.5, Django 5.2.20, Chromium 156.0.8078.159.
  Mindkét böngészőméret friss ideiglenes SQLite-állapotot és kizárólag helyi
  levélbefogást használt. A pontos újrafuttatási parancsok a
  [fejlesztői átadásban](../../tasks/MAIR-003-builder-handoff.md) állnak.
- `migrate --noinput --verbosity 0`: 0 kilépési kód.
- `manage.py check`: 0 rendszerhiba, 0 elnémított ellenőrzés.
- `makemigrations --check --dry-run`: nincs változás.
- `manage.py test`: 27 teszt, 26,101 s, OK, 0 kilépési kód.
- `browser_check.py`: 0 kilépési kód.

| Nézet | Eredmény |
| --- | --- |
| 360 × 900 | Siker: telepítés, vendégűrlap, Admin-meghívás, helyi levél, két azonnali belépés, újrabelépés, profilszeparáció, SQLite/jelszókivonat, konfiguráció újraindítás után, napló, billentyűzet és tördelés. |
| 1280 × 900 | Siker: ugyanaz a teljes ellenőrzéssor külön adatbázison és böngészőkörnyezetekben. |

A párhuzamos kibocsátásnál egy függő rekord és egy levél; a párhuzamos
beváltásnál egy 302/User-munkamenet és egy 400 munkamenet nélkül. A privát
fájlos hibapróbában a visszagörgetett meghívás hivatkozása érvénytelen volt.
A szkript mindkét beváltási út nyers kéréscímének hiányát is ellenőrizte a
szervernaplóban. Ez az összesítő nem tartalmaz nyers naplót, levelet,
kérési utat, sütit, kódot, képernyőképet vagy adatbázist.
