# Fejlesztői átadás — MAIR-003 v1.0

A Vendég az első Admin létrehozása után a belépőoldalról regisztrálhat. Az első
jelszó sikeres mentése az önkiszolgáló és az Admin által indított úton is
létrehozza és azonnal belépteti a Usert. A mentés válasza 302 → `/`; a meglévő
főoldali út onnan a bejelentkezett fiók saját `/profil/` oldalára vezet.

- **Szerződés:** [feladat](MAIR-003.md) és [termékterv](../product/brief-MAIR-003.md)
  @ `d43b92cd460bedb2ff1763842e751b72de9f4d77`; irányadó követelmények:
  `b8a1cfd18b11de3412105d7684c573ea0d558bcb:docs/product/requirements.md`.
- **Kódcommit:** `3bdb75fe5218c28094be2ee8def7a593f20fb96a` a helyi `dev/mair-round1` ágon.
- **Érintett kód:** útvonalak és verzió (`mair/`), regisztráció és beváltás
  (`gazda/views.py`, `invitations.py`, `middleware.py`, `forms.py` és a
  vendégsablonok), regresszió (`gazda/tests/`, `scripts/browser_check.py`),
  helyi használat (`README.md`). Nincs új tábla, migráció vagy külső függőség.
- **Státusz:** fejlesztői ellenőrzés sikeres, független felülvizsgálatra kész.

## Újrafuttatás

A repó gyökeréből, a README szerinti függőségekkel, Bash-ben:

~~~sh
set -eu
umask 077
source .venv/bin/activate
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export MAIR_DB_PATH="$work/mair.sqlite3" MAIR_MAIL_PATH="$work/mail"
export MAIR_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export MAIR_SETUP_CODE="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python manage.py migrate --noinput --verbosity 0
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
browser_output=$(mktemp -d "$work/browser.XXXXXXXX")
python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$browser_output"
git diff --check
~~~

A Django-futtató külön fájlalapú ideiglenes tesztadatbázist készít. A
böngészőszkript szélességenként saját üres próbaadatbázist, külön helyi
levélkönyvtárat, kulcsot, kódot és loopback portot hoz létre; az Admin, a
Vendég és a címzettek böngészőkörnyezetei különállók.

## Elfogadási feltételek

| Feltétel | Eredmény és ellenőrzés |
| --- | --- |
| AC-01 | Siker (Django + Chromium): mindhárom belépő út a telepítőre irányít; hibás kód után nulla fiók, helyes kód után pontosan egy Admin, telepítő 404. |
| AC-02 | Siker (Django + Chromium): üres, hosszú és hibás mezők kiszolgálói hibajelzése, nincs fiók vagy levél; a link és visszaút billentyűzettel, látható fókusszal elérhető. Mindkét szélességen címkék és vízszintes görgetés nélküli tördelés. |
| AC-03 | Siker (Django): normalizált címzett, privát helyi fájl, loopback és ténylegesen átadott port; nincs fiók, profil vagy belépés. Írás után szimulált hiba esetén a visszagörgetett fájlban szereplő link sem váltható be; az ismétlés sikeres. |
| AC-04 | Siker (Django; böngészőben is egy címütközés): foglalt Admin és User, normalizálás, ismétlés, mindkét sorrend és egyidejű kérések külön SQLite-kapcsolatokon. Megmarad a név, lejárat, egy levél és az élő link; a vendégvisszajelzés azonos és egyszeri. |
| AC-05 | Siker (Django): mindkét indításnál 24 → 1 óra; határ előtt él, a határon és utána nem. Új link kiadható, a régi érvénytelen marad. |
| AC-06 | Siker (Django): hibás jelszó, ismételt GET, hamis/csonka/használt link, GET és POST közötti lejárat és tranzakción belüli lejárat. Két egyidejű POST: egy 302 és User-munkamenet, egy 400 munkamenet nélkül. |
| AC-07 | Siker (Django + Chromium): két külön címzett azonnal a saját profiljára jut, a jelszó kivonat; kijelentkezés után a link 400, a rendes belépés működik. |
| AC-08 | Siker (Django + kódszemle): bejelentkezve nincs fiókváltás vagy fogyasztás, kilépés után beváltható; CSRF 403, váratlan mező/fájl 400, tiltott metódus 405. A két vendégúton no-store, a beváltásnál no-referrer; a napló és a hibaoldal nem közöl nyers linket. |
| AC-09 | Siker (Django + Chromium): látogató belépésre jut, User az Admin-funkcióknál 403-at kap, két mentett User-profil elkülönül, az Admin meghívása és újraindítás utáni konfigurációja is működik. |
| AC-10 | Siker (Django + Chromium + kódszemle): mindegyik érintett láblécben egyszer `0.1.1-dev`; az egyetlen futásidejű forrás a `mair/settings.py` `MAIR_VERSION` beállítása. Teljes regresszió lefutott. |

[Kitakart futási bizonyíték](../evidence/MAIR-003/ellenorzes.md).

## Felülvizsgálat és visszalépés

- Függetlenül ismétlendő a két regisztráció, a címütközés, a párhuzamos
  beváltás és a szerepkör-/profilpróba. A Chromium-próba nem igazol más
  böngészőt, fizikai telefont, éles kézbesítést vagy külső proxynaplózást.
- A beváltás megtartja a szűk, meglévő Chromium-kompatibilis CSRF-kivételt
  a `no-referrer` melletti azonos eredetű dokumentumnavigációra; továbbra
  is szükséges a CSRF-süti és az egyező token. A nem támogatott metódusokat
  a kapu zárja ki, ahol a CSRF egyébként a 405 előtt 403-at adna.
- Élesítés nincs. A korábbi kód külön korábbi tesztállapottal indítható;
  a közös táblában az új kérelmeket a régi kód is beválthatná. Nem történt
  push, merge, telepítés, külső levélküldés vagy valódi adathasználat; a
  `local_start.sh` változatlan.
