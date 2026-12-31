# MAIR-005 – Második kör: bejövő XLSX és partnernyilvántartás

**MAIR-005 / Ready / v1.0** · [Szülőterv v1.0](../product/brief-MAIR-005.md) · docs/tasks/MAIR-005.md · fejlesztő · kötelező · dev/mair-round2 · alap f9d5a67 · cél 0.2.0-dev

Gazdálkodóként a feltöltött bejövő számláimat külön indítással betöltöm, tételeiket visszakeresem, partnereimet karbantartom. Forrás: `git show 3c08e98517949dca0dd018c0fc1691d4184d4275:docs/product/requirements.md`. REQ-003 teljes a -02 kivételével, REQ-007 és REQ-001-09; nincs API, kimenő import, bevallás vagy tételkijelölő, külső szolgáltatás, levélküldés vagy telepítés éles rendszerre.

## Felület és hozzáférés

Kiindulás: gazda/models.py, views.py (require_farmer_profile), forms.py, profile_fields.py, error_tracking.py, middleware.py, templates/gazda/base.html és static/gazda/site.css a gazda alatt, mair/urls.py, mair/settings.py, gazda/tests/, scripts/browser_check.py. Meglévő magyar megjelenés és hibakezelés. Adózás alatt Számla import, Számlák, Partnernyilvántartás. Az alábbi utak közös előtagja /adozas/.

- Minden kérésnél aktív User vagy Admin kizárólag saját FarmerProfile.owner alapján; vendég bejelentkezésre, profil nélkül 403 és profilhivatkozás. Nincs kliensoldali profilválasztás. Idegen vagy nem létező objektum 404, vegyes kijelölést az első írás előtt egészben elutasítani. Módosítás csak CSRF-védett POST, egyéb író metódus 405; siker után átirányítás, hibánál magyar összegzés és mezőhiba.
- GET szamla-import/ időrendben legújabb elöl, név, helyi idő, méret, azonosító, kijelölés. POST feltoltes/ ezen út alatt: multipart files, minden elfogadott fájl önálló, változatlan bájtokkal, eredeti alapnévvel és szerveridővel, azonos névnél is. Nincs automatikus import. Ugyanitt GET <id>/letoltes/ csak mellékletként, biztonságos név, nosniff, no-store; POST <id>/torles/ megerősítve csak az archív példányt törli. POST import/ ismételt ids mezővel, legalább egy, legfeljebb tíz különböző azonosító. Fájlonként siker, fejléc- és tételdarabszám, figyelmeztetések vagy hibák.
- GET szamlak/ alapból nem töröltek, GET szamlak/<id>/ összes fejlécmező és sorszám szerinti összes tétel. POST szamlak/<id>/torles/ megerősítés után csak isDeleted=true. GET partnerek/ lista, GET/POST partnerek/uj/ és partnerek/<id>/ a létrehozó és módosító űrlap, POST partnerek/<id>/torles/ megerősített törlés.
- Számlalistán minden előírt fejléc- és tételmező választható: field, q, sort, dir=asc|desc, page (1-től, 25 számla); engedélyezett mezőkulcsok, szöveg részlet, más típus pontos érték, külön hiány-szűrés. Tételtalálatból egyszeri számla, rendezéshez legkisebb nem üres tételérték, hiány utolsó, döntetlenben azonosító; alap kelte csökkenő. Hibás paraméter 400. Keresés ne kerüljön naplóba. Üres archívum, lista, nincs találat és üres kijelölés külön üzenet, következő művelettel.

## Adatszerződés

Helyi NAV-szerkezetvizsgálat: Fejléc adatok és Tétel adatok, első sor oszlopcímekkel. REQ-003-01 két felsorolása sorrendben pontos mezőjegyzék és kötelező leképezés (38 A–AL és 36 A–AJ); a fejléc opcionális AM „Az adatszolgáltatás maga a számla” nem üzleti mező. Cím szerint, szélső szóköz nélkül, munkalaponként azonosíts; sorrendcsere működjön. Hiányzó, ismételt vagy ismeretlen oszlop, más lapkészlet, üres adatlap hiba. Teljesen üres sor átugorható.

- Szöveges azonosítók vezető nullákkal, körülvágva, számlaszám kis- és nagybetűt megkülönböztetve. Kötelező mindkét lapon számlaszám és nyolcjegyű eladói törzsszám; fejlécben kelte és eladónév, tételben pozitív egész sorszám. Adószámrészek 8/1/2 számjegy, ország/pénznem 2/3 betű, dátum Excel-dátum vagy ÉÉÉÉ-HH-NN, idő nélkül. Sorszámok egészek, összegek, árfolyamok, mennyiségek és adómértékek pontos decimális értékek a forrás egységében, előjellel, átszámítás és néma kerekítés nélkül; szám vagy tizedespontos/vesszős számjegysor, exponenciális alak is. SQLite visszaolvasási pontosságot tesztelni, szükség esetén veszteségmentes szöveges tárolás numerikus rendezéssel. Jelölők Igen/Nem vagy logikai értékek. Üres és n/a → NULL, kötelezőnél hiba; nulla, Nem és hiány megjelenítésben is külön. Más mező szöveg, ne csonkíts.
- Egyedi adatbáziskulcs (profil, számlaszám, eladói törzsszám); fájlon belül pontosan egy fejléc és legalább egy kapcsolt tétel, árva vagy kettős tételsorszám hiba. Tételnek saját azonosító és egyedi (számla, sorszám); ismétlődő vevő/eladó mezőket is külön őrizni. A vevő hazai adószámát összevetni a profil taxpayer_id, vat_code, county_code mezőivel; hiány vagy eltérés figyelmeztetés, nem kizárás. Csak bejövő teljes exportot kérj, ezt a felhasználó jelölőnégyzettel erősítse meg feltöltéskor; fájlnév vagy vevőegyezés nem megbízható irányjelző.
- Partner: REQ-007 nyolc eladómezője, kötelező név és törzsszám, többi opcionális, profilmezőkkel azonos formátum. Egyedi (profil, törzsszám), ütközés mezőhiba. Importban fejlécsorrendben az utolsó előfordulás frissíti a gépi rekordot. Kézi létrehozás vagy mentés az egész rekordot védi automatikus átírástól. Törzs módosítása vagy törlése nem változtat számlát; hiányzó régi kulcs új importtal újraképződhet. Profil megszűnésével saját kapcsolt adatai is törlődjenek a meglévő fióktörlési rendben.

## Tranzakció és védelem

Legfeljebb 10 fájl/kérés, 10 MiB/fájl, 20 MiB összesen; korai korlátozás a feltöltési folyamban. Csak .xlsx és valódi OOXML; import előtt is ellenőrizd a korlátokat. ZIP legfeljebb 500 tag és összesen 50 MiB kibontva, tényleges olvasáskor is; laponként legfeljebb 50 000 adatsor. Sérült, titkosított, makrós, képletes vagy külső hivatkozásos dokumentum elutasítandó, nincs kicsomagolás lemezre vagy hálózati feloldás. Szülőterv szerinti olvasó és védett XML, függőségek a requirements.txt-ben. Feltöltési formahiba ne hozzon létre archív példányt; üzleti hibás, már archivált fájl javításig is visszakereshető.

Kijelölés feldolgozása növekvő feltöltési idő, majd azonosító szerint. Teljes validálás után fájlonként saját transaction.atomic, tulajdon és létezés újraellenőrzésével. Fejléc felülírás, isDeleted=false, teljes régi tételkészlet cseréje és partnerkezelés együtt. Későbbi sikeres import nyer. Írási hiba vagy zárolás: teljes fájl visszagörgetése, újrapróbálható jelzés; többi fájl önálló. Hibalista: fájlazonosító, munkalap, 1-től számolt fizikai sor, mező, ok; nem alkalmazható helyen „–”. REQ-001-10 szerinti hibaazonosító és technikai ok, adatok, fájlnév, keresőkifejezés, nyers kivételüzenet vagy tartalom nélkül. Ne legyen publikus tárolás, külső továbbítás vagy érzékeny diagnosztika.

## Elfogadás és bizonyíték

A = automatizált, B = Chromium 360 és 1280 px, E = ellenőri szemle. Kizárólag saját generálású szintetikus munkafüzetek, az eredeti fájlt teszt sem olvashatja.

1. A+B: mindkét szerep, vendég, hiányzó profil, másik profil minden végponton, vegyes azonosítók, CSRF és metóduspróbák a fenti eredménnyel; azonos üzleti kulcs két profilban működik.
2. A+B: azonos nevű kettős feltöltés, letöltés bájtegyezése, időpont, külön import, archív törlés számlavesztés nélkül; üres állapotok. A: minden korlát határán és felette, hibás csomagok és aktív tartalom biztonságos elutasítása.
3. A: mind a 74 mező külön ellenőrzött értéke, módosító és devizás eset, oszlopcsere, dátum, tört, negatív, nulla/Nem/hiány. A+B: eltérő vevő mellett siker, hibás sor helyesen lokalizált hiba.
4. A: hiányos séma, kulcsütközés, árva és tétel nélküli fejléc, utolsó hibás sor, partnerírásnál kényszerített kivétel esetén előtte/utána azonos üzleti állapot. Párhuzamos ismétlés nem duplikál, kevert kötegben csak sikeres fájlok hatnak. A+B: törlés, újraimport kevesebb tétellel, helyreállított fejléc, nincs régi sor.
5. A+B: partner létrehozás, duplikáció, módosítás, újraimport utáni kézi védelem, törlés, változatlan számlakép; keresés, rendezés, részletek, lapozás. A: minden mező mindkét rendezési irányban, gépi frissítés és profiltörlés.
6. B+E: billentyűzet, fókusz, címkék, hibák felolvasása, aktuális menü, nincs oldalszintű vízszintes kilógás; széles táblázat saját görgetéssel. MAIR_VERSION egy forrásból 0.2.0-dev belépéskor és belül, CHANGELOG.md friss. A+E: szintetikus jelzőérték nem szivárog naplóba vagy másik fiókba; mérj időt és csúcsmemóriát nagy mintán.

README szerinti új elszigetelt környezet, ideiglenes MAIR_DB_PATH, MAIR_MAIL_PATH, MAIR_LOG_PATH, új MAIR_SECRET_KEY és MAIR_SETUP_CODE, csak helyi levélháttér. Új additív migráció üres és f9d5a67 szintetikus adatbázison, meglévő fiók és profil változatlan. Mentésből visszaállítás próbája korábbi kóddal, adatvesztő visszamigrálás nélkül.

~~~sh
python manage.py migrate --noinput
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$(mktemp -d)"
~~~

Elvárt nulla hiba, hiánytalan migrációk és zöld régi és új utak. Fejlesztő: docs/tasks/MAIR-005-builder-handoff.md kódazonosítóval, AC-térképpel, parancsokkal, mérésekkel, visszaállítással és hiányokkal; docs/evidence/MAIR-005/ csak tisztított szintetikus bizonyíték, sem adatbázis, sem nyers napló, titok vagy eredeti állomány. Független ellenőr ismételje meg a próbákat, különösen izoláció, pontosság, visszagörgetés és mobil. Nincs induló döntési akadály; eltérés csak indokolt verziózott tervmódosítással. Tervezéskor nem futott alkalmazásteszt.
