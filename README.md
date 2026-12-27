# MAIR — helyi gazdálkodói fiók

A MAIR-001 szelet az első Admin fiókot, az Admin által létrehozott User fiókot és a két
elkülönített, mentés után csak olvasható gazdálkodói profilt kezeli. Kizárólag helyi HTTP
fejlesztői használatra készült; nem éles telepítési útmutató.

## Helyi indítás

Python 3.13-mal a repó gyökeréből, Bash-ben:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
read -rsp 'MAIR_SECRET_KEY: ' MAIR_SECRET_KEY; echo
export MAIR_SECRET_KEY
read -rsp 'MAIR_SETUP_CODE: ' MAIR_SETUP_CODE; echo
export MAIR_SETUP_CODE
umask 077
python manage.py migrate
python manage.py runserver 127.0.0.1:8000 --insecure
```

A `MAIR_SECRET_KEY` legyen hosszú, véletlen és ugyanahhoz az adatbázishoz újraindításkor is
ugyanaz; tárolja helyi jelszókezelőben. A különálló `MAIR_SETUP_CODE` erős, helyi egyszeri
telepítői kód legyen. Az üres vagy hiányzó kód letiltja a regisztrációt; az Admin létrejötte
után a változó elhagyható (`unset MAIR_SETUP_CODE`, majd újraindítás). Semmit ne írjon
Gitbe vagy parancssori argumentumba ezekből.

Nyissa meg: <http://127.0.0.1:8000/>. A `--insecure` kapcsoló csak ezen a helyi
fejlesztői szerveren adja ki a statikus CSS-t kikapcsolt Django DEBUG mellett.
Az SQLite alapértelmezett helye `mair.sqlite3`; a fejlesztői példány elkülönítéséhez
megadható a `MAIR_DB_PATH` környezeti változó. Teszthez válasszon új adatbázist, ne írja
felül a meglévőt.

Első beállítás → Admin belépés → Felhasználókezelés → új User → saját profil mentése.
A User külön munkamenetben lép be és menti saját profilját. A kezdeti User-jelszó kézi,
helyi átadása az első fejlesztési kör feltételezése; nem jóváhagyott éles eljárás.
Kijelentkezés után újra belépve a mentett profil ismét olvasható.

## Ellenőrzés

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Az automata teszt külön ideiglenes, fájlalapú SQLite-adatbázist használ. Böngészőpróba
helyileg elérhető Chromiummal, új szintetikus adatbázissal mindkét mérethez:

```bash
python -m pip install -r requirements-browser.txt
python scripts/browser_check.py --chromium "$(command -v chromium)" --output /tmp/mair-browser
```
