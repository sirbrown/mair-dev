# MAIR-005 — fejlesztői átadás független ellenőrzésre

**MAIR-005 / v1.0 · 0.2.0-dev · `dev/mair-round2`**
**Kód:** `e49ce60f3b92affcdb86e8306f6187b5b368a8b9`
**Szerződés:** [feladat](MAIR-005.md) és [termékterv](../product/brief-MAIR-005.md), mindkettő `5127cb51785d31f6d26557f893af8dec00fa6aa3`. Követelményforrás: `git show 3c08e98517949dca0dd018c0fc1691d4184d4275:docs/product/requirements.md`.

A saját profilos User és Admin archiválhatja a bejövő teljes NAV XLSX-exportot; a fájlokat külön kijelölve importálja. A számlákat és tételeket keresheti, rendezheti és megtekintheti. A kézzel mentett partneradatot az import nem írja felül. Az archivált bájtok, a számla és a partner életciklusa különválik.

## Kódhelyek és döntések

- `gazda/invoice_schema.py`: a 38 fejléc- és 36 tételoszlop cím szerinti, sorrendtől független leképezése; az opcionális AM nem üzleti mező.
- `gazda/invoice_import.py`: ZIP-/XML-ellenőrzés, védett openpyxl olvasás, pontos cellaérték, teljes fájl elővalidálása és atomi fejléc–tétel–partner írás. A numerikus XLSX-cella XML-értéke nem halad át lebegőponton. A rögzített openpyxl-verzió belső olvasófelületét célzott teszt fedi; függőségfrissítéskor ezt külön ismételni kell.
- `gazda/models.py`, `gazda/apps.py`, `gazda/migrations/0004_invoice_archives_and_partners.py`: profilhoz kötött új táblák, adatbázis-egyediség és törlési kaszkád. A decimális érték SQLite-ban pontos szövegként tárolódik, numerikus összehasonlítással rendeződik. A tételsorrend és a számlalista egyaránt ezt használja.
- `gazda/invoice_views.py`, `gazda/middleware.py`, `mair/urls.py`: profilkapu, CSRF előtti metódus- és feltöltésfolyam-ellenőrzés, CSRF-védett írás, tulajdonos szerinti lekérdezések, biztonságos letöltés és műveleti hibaazonosítók. A fájlbájtok az SQLite részei, nem publikus állományok.
- `gazda/templates/gazda/` és `gazda/static/gazda/site.css`: magyar navigáció, képernyőmérethez igazodó lapok és önállóan görgethető táblázatok.
- `gazda/tests/test_mair005.py`, `gazda/tests/nav_fixtures.py`, `scripts/*mair005*`: szintetikus próbák. A korábbi naplóregresszió az egyetlen verzióforráshoz hasonlít; a MAIR-005 teszt külön ellenőrzi a konkrét `0.2.0-dev` megjelenését.

## Elfogadási térkép

| Pont | Eredmény és megismételhető bizonyíték |
|---|---|
| AC1 | Django és Chromium (360/1280): User, Admin, vendég, profil nélküli fiók; 404 idegen objektum és vegyes kijelölés; CSRF és 405; azonos üzleti kulcs külön profilban. A Django-teszt végpontonkénti mátrixot futtat. |
| AC2 | Django és Chromium: azonos nevű példányok, időpont, bytegyező melléklet, külön indítás, üres állapotok, archívtörlés számla megtartásával. Django: 10/11 fájl, 10 és 20 MiB határ, 500 ZIP-tag, 50 MiB kibontva, 50 000 fizikai adatsor; sérült, titkosított, makrós, képletes, külső hivatkozásos és entitásos próbák. |
| AC3 | Django: mind a 74 mező rögzített várt értékkel; csereoszlopok, hiányzó AM, deviza, módosítás, pontos XML-szám, Excel- és ISO-dátum, negatív, tört, nulla/Nem/hiány. Chromium: eltérő vevővel siker és sorhelyes hiba. |
| AC4 | Django: hiányos/hibás séma, kulcsütközés, árva tétel, tétel nélküli fejléc, utolsó sor és kényszerített partnerírási hiba után változatlan üzleti állapot; párhuzamos ismétlés és vegyes köteg. Mindkét böngészőméret: törlés után helyreállított fejléc és kevesebb tétel, régi sor nélkül. |
| AC5 | Django és Chromium: partnerlétrehozás, duplikáció, módosítás, kézi védelem, törlés változatlan számlaképpel, keresés, rendezés, részletek, lapozás. Django: minden mezőn tényleges sorrend ellenőrzése mindkét irányban, gépi frissítés és a fiókkal együtt történő kaszkádtörlés. |
| AC6 | Chromium 360/1280: billentyűzet, fókuszjelzés, címkék, `role=alert`, mezőhöz kapcsolt hiba, aktuális menü, nincs oldalszintű vízszintes kilógás; görgethető tételtábla. Django/Chromium: a szintetikus jelzők nem jelennek meg másik fiókban vagy naplóban. Mérési adatok az [eredményjegyzékben](../evidence/MAIR-005/eredmenyek.md). A képernyőolvasó tényleges hangkimenetét nem teszteltem; a Chromium által elérhető szemantikát ellenőriztem. A `CHANGELOG.md` a megrendelő kérésére változatlan, frissítése a review után az ő feladata. |

## Ellenőrzés megismétlése

Friss virtuális környezetben telepítendő `requirements.txt` és `requirements-browser.txt`. A helyi parancsokhoz a README szerint külön privát, ideiglenes `MAIR_DB_PATH`, `MAIR_MAIL_PATH`, `MAIR_LOG_PATH`, új `MAIR_SECRET_KEY` és `MAIR_SETUP_CODE` szükséges. A böngésző-, migrációs és mérőszkriptek maguk is külön ideiglenes környezetet nyitnak.

~~~sh
python -m pip check
python manage.py migrate --noinput
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$(mktemp -d)"
python scripts/browser_check_mair005.py --chromium "$(command -v chromium)" --output "$(mktemp -d)"
bash scripts/mair005_migration_check.sh
python scripts/mair005_benchmark.py
~~~

A Django-futásban **54/54 teszt** sikerült. A korábbi és új Chromium-próba is sikerült 360 és 1280 képponton. A sémavizsgálat nem mutatott hiányzó migrációt. A `0004` üres SQLite-on és a `f9d5a67` alatt létrehozott szintetikus adatbázison is felment; a korábbi fiók/profil mezőről mezőre változatlan maradt. Visszaállításkor a leállított kiszolgáló frissítés előtti másolatát kell a korábbi kóddal indítani. A szintetikus próbában a régi kóddal belépés és profilmegnyitás sikerült, adatvesztő visszamigrálás nélkül. A mentés az archivált fájlokat is tartalmazza; csak privát helyen tárolható.

A NAV-minta csak helyi szerkezetellenőrzés forrása volt; a tesztek és képernyőképek önállóan generált mintákat használnak. Nincs éles teszt vagy külső levélküldés. Az átadás nem független jóváhagyás: az ellenőrtől különösen a profilizoláció, a számok pontossága, a fájlonkénti visszagörgetés és a mobil/billentyűzetes használat megismétlését kérem.

## Javítási átadás — F-01, F-02 és K-01 (2026-12-31)

**Kód:** `d91467372fe405a03cdec107fc1eba1ff33efc51` · **Szerződés:** v1.0 változatlan, AC3 [Ready v1.1 kiegészítés](MAIR-005-addendum.md) @ `2659da299bd0e34d9712beac01e9f7b5aacfed85` · **Kiindulás:** [független ellenőrzés](MAIR-005-review-report.md) @ `22c0a9b`.

| Pont | Javítás és felülvizsgálati támpont |
|---|---|
| AC2 / F-01 | A közös csomagellenőrzés feltöltéskor és az archivált példány újraellenőrzésekor is tiltja a számított és külső névdefiníciókat. A közvetlen belső A1-hivatkozás és tartományegyüttes engedélyezett. Az automatizált próba globális és munkalapszintű neveket ellenőriz, elutasításkor összeveti az üzleti állapotot, feltöltéskor az archívumszámot is. |
| AC4, AC5 / F-02 | Az import a partnerűrlap mezőszabályait alkalmazza a gépi létrehozás és frissítés előtt; a profil és partner formátummintái közösek. Hiba esetén a forrás munkalapja, sora és oszlopa látható, az egész fájl üzleti állapota és archív bájtjai változatlanok. A kézzel védett partnerhez továbbra sem írunk, így ilyen esetben az eladó forrásértékei megmaradnak a számlán. Érvényes gépi partner módosítás nélküli kézi mentését a Django és a Chromium is ellenőrzi. |
| AC3 / K-01 | Az önálló tételszintű ellenőrzés csak a normalizált törzsszámot hasonlítja a profilhoz. Egyező fejlécnél az eltérő és hiányzó tételekre soronként jelzés jár; a sikeres import megőrzi az eltérő értéket, illetve a NULL-t. Eltérő fejlécnél az egyező tételre nem jár jelzés. A formátumhiba továbbra is blokkol. |
| AC1, AC6 | A jogosultsági és megjelenítési regressziókat a teljes tesztcsomag ellenőrzi. Az F-03 változásnapló a megrendelő hatáskörében, itt nem változott. |

A két böngészőszkript új helyi környezetben, 360 és 1280 képponton futott; a pontos parancsok, eredmények és képek a [szintetikus bizonyítékok között](../evidence/MAIR-005/eredmenyek.md#javítási-ellenőrzés) találhatók. Az eredeti NAV-munkafüzetből csak a csomag szerkezetét vizsgáltuk helyben; a tesztek nem olvasták.

**Adatkezelés és visszaállítás:** nincs új migráció vagy függőség, és nincs korábban tárolt partneradatot átíró lépés. A javítás előtti állapothoz sémavisszamigrálás nem kell; üzleti adat visszaállításához a frissítés előtti biztonsági másolat szükséges. A meglévő mentés-visszaállítási próba üres és korábbi szintetikus SQLite-adatbázissal sikeres.

**Független ellenőrnek:** ismételje meg a névdefiníció feltöltési és archív importágát, a hibás késői partneradat miatt teljes egészében elutasított fájlt, valamint az egyező fejléc és eltérő tétel közös böngészőjelenetét.
