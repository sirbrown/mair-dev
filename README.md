# MAIR — helyi gazdálkodói fiók

[Fejlesztési változásnapló](CHANGELOG.md) – verziónkénti változások és ellenőrzések. Minden új tesztváltozat átadása előtt frissítendő.

A MAIR kezeli az első Admin fiókot, az önkiszolgáló User-regisztrációt, az Admin-meghívást,
a fiókok életciklusát és a fiókonként elkülönített, szerkeszthető gazdálkodói profilt. Kizárólag helyi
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
(`mktemp -d`), és az abban kijelölt külön fájlra/könyvtárra állítsa a `MAIR_DB_PATH`, `MAIR_MAIL_PATH` és `MAIR_LOG_PATH` változókat. Csak szintetikus fiókokkal próbáljon. A próba után
állítsa le a kiszolgálót, és csak az erre a próbára létrehozott könyvtárat távolítsa el
az SQLite-fájllal és a befogott levelekkel együtt. Ne töröljön meglévő adatbázist vagy más
próba/környezet leveleit.

Meglévő helyi adatbázis frissítése előtt leállított kiszolgálónál készítsen védett mentést.
Visszalépéshez a korábbi kódot külön, a frissítés előtti másolattal indítsa; függő
meghívókat a régi alkalmazással ne szolgáljon ki.

### Fiókok és gazdálkodói profil

A Felhasználókezelésből az Admin meghívhat, szerepet módosíthat, jelszó-visszaállítást
indíthat, inaktiválhat, reaktiváló linket küldhet és külön megerősítéssel törölhet.
Az utolsó aktív Admin fiókja védett. Az inaktiválás megőrzi az adatokat, az inaktív fiók
reaktiválását a nyilvános regisztráció is elindíthatja. A link megnyitása nem módosít fiókot,
új jelszót kell beállítani. A nyilvános felület a cím állapotát nem árulja el. A visszaállító
link beváltása után az új jelszóval külön kell belépni.

A gazdálkodói profil nélkül is használható a fiók. A saját mentett profil a Szerkesztés
gombbal javítható. A tíz kötelező mező mellett az opcionális mezők és a bankszámlák már az
első mentéskor is rögzíthetők. A számlasornál az Eltávolítás jelölés a Mentéskor érvényesül;
a Mégse semmilyen változtatást nem végez.

### Hibakeresés helyben

A UTF-8 JSON-soros hibanapló alapból `$XDG_STATE_HOME/mair/errors.jsonl`, ennek hiányában
`~/.local/state/mair/errors.jsonl`. A `MAIR_LOG_PATH` fájlnevet (nem könyvtárat) jelöl;
a repón, a webgyökéren és a statikus tartalmon kívüli privát helyet válasszon. A fájl
0600 jogú, a program az új naplókönyvtárat 0700 joggal hozza létre. Legfeljebb 5 MiB-os
aktív fájl mellett három korábbi példány van (`.1`–`.3`). Egy helyi kiszolgálófolyamat
szálai közösen forgatják a fájlt; több folyamat ugyanarra a fájlra ne írjon. Ha a
fájl nem írható, ugyanaz a szűrt esemény és egy rövid figyelmeztetés kerül a standard
hibakimenetre; ellenőrizze a jogosultságot és a szabad helyet.

A lap vagy a válasz `X-Error-ID` fejlécében látott azonosítóval keressen, a csillag
az aktív és a forgatott példányokat is vizsgálja:

```bash
read -r -p 'Hibaazonosító: ' hibaazonosito
grep -F -- '"id":"'"$hibaazonosito"'"' "${MAIR_LOG_PATH:-${XDG_STATE_HOME:-$HOME/.local/state}/mair/errors.jsonl}"*
```

A napló nem személyes auditarchívum: nem rögzít nyers kérést, kivételüzenetet vagy
levéltartalmat. Éles vagy külső webszerver saját naplóit, megőrzését és hozzáférését
külön kell megtervezni. A végleges törlést az alkalmazás nem tudja visszavonni.

## Ellenőrzés

```bash
umask 077
proba=$(mktemp -d)
export MAIR_DB_PATH="$proba/proba.sqlite3" MAIR_MAIL_PATH="$proba/levelek" MAIR_LOG_PATH="$proba/hibak.jsonl"
read -r MAIR_SECRET_KEY MAIR_SETUP_CODE < <(python -c 'import secrets; print(secrets.token_hex(32), secrets.token_hex(24))')
export MAIR_SECRET_KEY MAIR_SETUP_CODE
python manage.py migrate --noinput
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

Az automata teszt külön ideiglenes, fájlalapú SQLite-adatbázist használ. Böngészőpróba
helyileg elérhető Chromiummal, új szintetikus adatbázissal mindkét mérethez:

```bash
python -m pip install -r requirements-browser.txt
python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$(mktemp -d)"
```

### Bejövő számlák és partnerek

A saját gazdálkodói profil birtokában az **Adózás → Számla import** oldalon a NAV
**bejövő, teljes XLSX-exportját** töltheti fel. A fájl változatlanul, privát
archívumba kerül. A számlákat külön lépésben, az archív fájlok kijelölésével
importálhatja. Az eredmény a fájlok mellett megadja a betöltött fejlécek és
tételek számát vagy a hiba helyét. A vevő eltérő adószáma figyelmeztetés, nem
akadály. A fájlok törlése nem törli a számlákat.

Az **Adózás → Számlák** listában fejléc- és tételmező szerint kereshet és
rendezhet. A töröltnek jelölt számlát egy későbbi egyező import teljes
tételcserével visszaállítja. A **Partnernyilvántartás** kézzel mentett adatait
nem módosítja az import; a partner javítása vagy törlése sem írja át a
számlákat. A mentés az SQLite-adatbázissal együtt az archív fájlokat is
tartalmazza, ezért tárolja privát helyen.

Az ismételhető szintetikus ellenőrzés: `python manage.py test`,
`python scripts/browser_check_mair005.py --chromium "$(command -v chromium)" --output "$(mktemp -d)"`,
`bash scripts/mair005_migration_check.sh` és `python scripts/mair005_benchmark.py`.
