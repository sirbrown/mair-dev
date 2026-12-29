# Fejlesztői átadás — MAIR-002 v1.0

**Státusz: a fejlesztői ellenőrzés sikeres; független felülvizsgálatra kész.** Az Admin
meghívót ad ki név és e-mail alapján. A címzett a helyben befogott levélből maga állítja be
első jelszavát, majd külön belépéssel éri el saját üres gazdálkodói profilját. A konfiguráció
csak a jövőben kiadott meghívókra hat. A belépőoldal és a belső oldalak lábléce: `0.1.0-dev`.

- **Szerződés:** [MAIR-002 v1.0](MAIR-002.md), [MAIR-B02 v1.0](../product/brief-MAIR-002.md)
  @ `fea2ffe46664b9f2bc1d79352868703edcec5010`. A PR #1 követelményforrása
  `f9a735085ea7a8ff723469b07d0109c7c346b06a:docs/product/requirements.md`; nincs beolvasztva.
- **Implementáció:** `f2c4598871d0edba351632173ea1effc1248ace2`,
  `dev/mair-round1`, helyi `/home/tibi/Projects/mair-round1`.
- **Érintett részek:** [űrlapok](../../gazda/forms.py), [nézetek](../../gazda/views.py),
  [meghívási műveletek](../../gazda/invitations.py), [modellek](../../gazda/models.py),
  [migráció](../../gazda/migrations/0002_invitation_configuration.py),
  [helyi levélbefogó](../../gazda/mail.py), [kéréskapu és CSRF](../../gazda/middleware.py),
  [beállítások](../../mair/settings.py), közös kontextus és magyar sablonok,
  [Django-próbák](../../gazda/tests/), [Chromium-próba](../../scripts/browser_check.py),
  [üzemeltetési jegyzet](../../README.md).

## Elfogadási kritériumok

| Azonosító | Fejlesztői eredmény és bizonyíték |
| --- | --- |
| AC1 · Verzió | **Megfelelt (B/S).** A beállításban egyetlen verzióérték van, a kontextusfeldolgozó a közös láblécnek adja át. A böngésző pontos, egyszeri verziószöveget ellenőriz a belépésen, profilon, beállításon, a meghívó űrlapján és a beváltó oldalon, mindkét méreten. |
| AC2 · Konfiguráció | **Megfelelt (A/B).** Az alapérték 24; az Admin menüből Tab/Enterrel eléri. Üres, tizedes alakú, nulla, negatív és túl nagy érték mezőhibát ad mentés nélkül; a felső határ elfogadott. Vendég átirányítás, User 403 mindkét adminisztratív útvonalon; Admin CSRF nélküli kérése 403. A böngésző menti az 1 órát, majd újraindítás és új belépés után visszaolvassa. |
| AC3 · Meghívás | **Megfelelt (A/B).** Név és normalizált e-mail; az Admin nem adhat jelszót, szerepet vagy idegen mezőt. Az érvénytelen adat, meglévő fiók, élő meghívás és CSRF-hiány nem ad ki új levelet. Sikeres kiadáskor az Admin visszajelzést kap, még csak ő szerepel a fióktáblában; a MIME-üzenetben egyetlen címzett és lokális, abszolút hivatkozás van. |
| AC4 · Beváltás | **Megfelelt (A/B).** Ismételt GET nem fogyaszt, két jelszómező, eltérésből javítható mezőhiba. A szerver ellenőrzi a korábbi jelszószabályt; siker esetén aktív User és Django-jelszóhash, fiókadat a tárolt meghívóból, automatikus belépés nélkül. Módosított, ismeretlen, lejárt és elfogyott link GET/POST esetén azonos magyar 400-at ad. A Chromium külön kontextusból lépteti be a címzettet. |
| AC5 · Lejárat és ütközés | **Megfelelt (A/S).** Külön, egyedi normalizált e-mailhez kötött UUID-rekord, UTC kiadási idővel és kiadáskori óraszámmal. A célhoz kötött Django-aláírás csak az UUID-t tartalmazza. Az 1 és 24 órás határ előtt 1 µs-mal érvényes, a határon már nem; ezt két konfigurációváltás sem módosítja. Újrakiadás új azonosítóval. A fájlalapú SQLite-próbában két érvényesített párhuzamos POST következménye 302 + 400 és egyetlen User; az első tranzakciós DB-utasítás a feltételes törlés, utána ugyanabban a tranzakcióban az Account mentése. |
| AC6 · Helyi levél | **Megfelelt (A/S).** Django filebased alosztály, alapból Gitből kizárt 0700 könyvtár, statikus gyökér elutasítva; a tesztben locmem, a böngészőpróbában tényleges fájlbefogás. Íráshiba vagy 0 befogás a kiadást/újrakiadást visszagörgeti. A beváltás válaszai `no-referrer` és `no-store` fejléccel mennek. A gyári nyers Django HTTP-napló ki van kapcsolva; a meghívóhoz csak takart út naplózható. A böngészőpróba ellenőrzi a nyers út hiányát a kiszolgáló naplójában; a beváltó oldalról nincs képernyőkép. |
| AC7 · Regresszió | **Megfelelt (A/B).** Üres DB-n a telepítői kapu a két új végpontra is vonatkozik. Az első Admin levél nélkül készül, a telepítés újraindítás után is 404. A 0001-es sémára épített szintetikus SQLite-fájl külön másolatán migráció előtt/után egyeznek a fiók- és profilrekordok; mindkét meglévő fiók belép és saját profilját látja. A böngészőben az új User üres profilt kap, megmaradtak a profil- és irányítószámhibák, a kétirányú profilizoláció és a munkamenet-visszajátszás ellenőrzései. |

## Futtatás és bizonyíték

Csak elkülönített, szintetikus adatok: Python 3.13.5, Django 5.2.20, fájlalapú SQLite,
Playwright 1.66.1, Chromium 156.0.8078.159 (headless). A böngészőszélességek 360 és 1280 px
(900 px magasság), méretenként eltérő munkamenetek, adatbázis és levélbefogó. A két méretben
magyar nyelv és címkék, billentyűzetes fókusz és űrlapbeküldés, mezőhiba és vízszintes
túlcsordulás hiánya ellenőrizve. A futás nem használta a munkafa meglévő adatbázisát.

| Parancs | Eredmény |
| --- | --- |
| `python manage.py migrate --noinput` | Siker, új ideiglenes adatbázisra. |
| `python manage.py makemigrations --check --dry-run` | Siker, nincs eltérés. |
| `python manage.py check` | Siker, 0 észrevétel. |
| `python manage.py test -v 2` | Siker, **16/16**; két külön SQLite-versenypróba és a migrációmásolat tesztje is. |
| `python scripts/browser_check.py --output "$out/browser"` | Siker, **360 és 1280 px**, újraindítással. |
| `git diff --cached --check` | Siker. |

[Django-napló](../evidence/MAIR-002/django.log) ·
[Chromium-napló](../evidence/MAIR-002/browser.log) ·
[360 px konfigurációs hiba](../evidence/MAIR-002/browser/360-03-configuration-error.png) ·
[1280 px helyi befogási visszajelzés](../evidence/MAIR-002/browser/1280-03-invitation-captured.png) ·
[360 px üres User-profil](../evidence/MAIR-002/browser/360-06-user-empty.png).
A képek nem tartalmaznak meghívóoldalt, levelet vagy böngészőcímsort. A repóba nem került
adatbázis, befogott levél, nyers meghívóút vagy futtatási titok.

## Felülvizsgálati fókusz és korlátok

- Kérjük az AC2–AC7 független újrafuttatását, különösen a két egyidejű beváltás, a beállítás
  váltása utáni pontos határ, a befogási hiba és a másolaton végzett frissítés ellenőrzését.
- A `no-referrer` miatt a Chromium űrlapnavigációja átlátszatlan Origint küld. A szűk
  kivétel csak az első jelszó POST-jára, azonos eredetűnek jelölt dokumentumnavigációra
  vonatkozik; a Django CSRF-süti és az egyező token változatlanul kötelező. Ellenpróba:
  hiányos metadata, idegen Origin, másik végpont vagy hiányzó CSRF-token → 403.
  A speciális POST-út Fetch Metadata támogatását Chromiumban ellenőriztük; más böngészőt,
  régi böngészőt és fizikai telefont nem vizsgáltunk.
- Helyi frissítés előtt leállított appból készítsen védett másolatot; visszaállításhoz a
  korábbi kódot a migráció előtti külön másolattal használja. Függő meghívókat a régi
  alkalmazással ne szolgáljon ki. Az éles kézbesítés és infrastruktúra nem volt része e
  feladatnak: különösen egy esetleges proxy saját kérésnaplóját külön kell ellenőrizni.
- Nem volt push, merge, telepítés vagy külső levél. Független felülvizsgálat még nem futott.
