# MAIR — helyi gazdálkodói fiók

A MAIR első szelete az első Admin fiókot, az önkiszolgáló User-regisztrációt, az Admin által kiadott User-meghívást és a
fiókonként elkülönített, mentés után csak olvasható gazdálkodói profilt kezeli. Kizárólag helyi
HTTP fejlesztői használatra készült; nem éles telepítési útmutató.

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
telepítői kód legyen. Az üres vagy hiányzó kód letiltja az első Admin létrehozását; az Admin létrejötte
után a változó elhagyható (`unset MAIR_SETUP_CODE`, majd újraindítás). Semmit ne írjon
Gitbe vagy parancssori argumentumba ezekből.

Nyissa meg: <http://127.0.0.1:8000/>. A `--insecure` kapcsoló csak ezen a helyi
fejlesztői szerveren adja ki a statikus CSS-t kikapcsolt Django DEBUG mellett.
Az SQLite alapértelmezett helye `mair.sqlite3`; a fejlesztői példány elkülönítéséhez
megadható a `MAIR_DB_PATH` környezeti változó. Teszthez válasszon új adatbázist, ne írja
felül a meglévőt.

Az első beállítás után a Vendég a Belépés → Regisztráció menüponton adhatja meg nevét és
e-mail-címét. Az Admin továbbra is az Adminisztráció / Felhasználókezelés oldalon hívhat meg
Usert. Az Adminisztráció / Konfiguráció alatt mindkét úthoz beállítható az új
jelszóbeállító linkek érvényessége (alapból 24 óra); a már kiadott linkek lejárata nem
változik. A címzett kijelentkezve nyissa meg a helyben befogott levél hivatkozását.
Az első jelszó mentése létrehozza a User fiókot és azonnal belépteti a címzettet, aki
kitöltheti saját üres profilját. Később a szokásos belépéssel érheti el a mentett profilt.

### Helyi levélbefogó és takarítás

Nincs külső kézbesítés: a Django fájlalapú befogója az alapértelmezett, Gitből kizárt
`.mair-mail/` könyvtárban hoz létre egy `.log` fájlt meghívónként. Teszteléshez a
`MAIR_MAIL_PATH` változóval külön, 0700 jogú (vagy még nem létező), Git-munkafán és
webgyökéren kívüli könyvtár adható meg. A szerver helyi felhasználójaként, helyi
szerkesztővel nyissa meg a megfelelő címzettnek szóló fájlt, és a hivatkozást közvetlenül
a helyi böngészőben nyissa meg; ne tegye terminálnaplóba, képernyőképbe, Gitbe vagy
megosztott anyagba. A fájl törlése önmagában nem érvényteleníti a meghívót.

Kézi próba előtt hozzon létre külön, hozzáférés-korlátozott ideiglenes könyvtárat
(`mktemp -d`), és az abban kijelölt külön fájlra/könyvtárra állítsa a `MAIR_DB_PATH`
és `MAIR_MAIL_PATH` változókat. Csak szintetikus fiókokkal próbáljon. A próba után
állítsa le a kiszolgálót, és csak az erre a próbára létrehozott könyvtárat távolítsa el
az SQLite-fájllal és a befogott levelekkel együtt. Ne töröljön meglévő adatbázist vagy más
próba/környezet leveleit.

Meglévő helyi adatbázis frissítése előtt leállított kiszolgálónál készítsen védett mentést.
Visszalépéshez a korábbi kódot külön, a frissítés előtti másolattal indítsa; függő
meghívókat a régi alkalmazással ne szolgáljon ki.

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
