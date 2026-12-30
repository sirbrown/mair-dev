# MAIR-004 – Első kör, harmadik tesztváltozat

**MAIR-004 / Ready / v1.0** · [Szülőterv v1.0](../product/brief-MAIR-004.md) · felelős: fejlesztő · kötelező · előfeltétel: MAIR-003, b6c8b5d · cél: 0.1.2-dev · docs/tasks/MAIR-004.md, dev/mair-round1.

Cél: visszakereshető hibák, teljes Admin-fiókkezelés, saját gazdálkodói profil folyamatos karbantartása és szerepkör szerinti navigáció. A szülőterv forrásai, kizárásai és döntései érvényesek. Csak helyi commit, nincs push, összeolvasztás, telepítés, valódi adat vagy külső levél. A local_start.sh, a meglévő adatbázis és levéltár érintetlen marad.

## Szerződések

**A – R1.** Vizsgálandó: mair/settings.py, mair/urls.py, gazda/middleware.py, views.py, forms.py, invitations.py, mail.py és hibasablonok. Kérésenként véletlen UUID, hibánál azonos érték a válasz X-Error-ID fejlécében és a magyar HTML-hiba vagy űrlap mellett; átirányításnál a céloldalon. Nem HTML vagy válasz nélküli szerverhibánál fejléc, ha lehetséges, illetve napló. A mezőhibák maradjanak használhatók, a nyilvános címellenőrzés minden kimenete azonos megjelenésű, azonosítóval is. A szokásos átirányítás nem hiba.

Helyi UTF-8 JSON-sorok: id, UTC ISO-8601 idő, settings.MAIR_VERSION, szint, művelet (rögzített útvonalnév vagy „ismeretlen”), HTTP-státusz ha van, típus, technikai okkód (pl. lejárt_link, sqlite_zárolás), váratlan hibánál modul, függvény, sorszám. A Django request/server/security eseményeket is biztonságos mezőkre kell leképezni, nem nyersen továbbítani; ugyanaz az eset azonos ID-val kereshető. MAIR_LOG_PATH: helyi privát fájl a kiszolgált és verziózott tartalmon kívül, alapból felhasználói állapotkönyvtárban, 0600, 5 MiB + 3 forgatott példány. Írási hiba esetén azonosan szűrt stderr és üzemeltetési jelzés, nincs rekurzió. README: hely, jogosultság, forgatás, ID-keresés. Minden kimeneten tiltott: nyers kivételüzenet, veremkiírás helyi értékekkel, teljes URL/útvonal, kérdéssor, fejléc, süti, kód, token, jelszó, levél, cím, személyes vagy űrlapadat. DEBUG marad hamis.

**B – R2.** Meglévő végpontok: mair/urls.py. GET /felhasznalok/ az Admin-lista, állapotválasztóval (mind/aktív/inaktív), üres állapottal és /felhasznalok/uj/ meghívással. Sor: e-mail, név, szerep, állapot, szerepváltás, jelszó-visszaállítás, inaktiválás vagy reaktiválás, végleges törlés. Nem elérhető műveletnél látható ok. Új útvonalak /felhasznalok/<int:pk>/<muvelet>/ alatt:

|Művelet|Szerződés|
|---|---|
|szerep|POST role=admin vagy user, kizárólag más fiókhoz|
|jelszo|POST aktív fiókra, csak a tárolt címre küld beállítólinket|
|inaktivalas|POST aktívra, adatok megmaradnak, régi munkamenetek és linkek érvénytelenednek|
|reaktivalas|POST inaktívra, csak linket indít|
|torles|GET külön összegzés a cél e-mailjével, profiljával és minden kapcsolt adat végleges elvesztésével; Mégse visszalép. POST csak a célhoz és verzióhoz kötött megerősítéssel, pontos e-mail újbóli beírásával és „Véglegesen törlöm” gombbal. Aktív és inaktív fiókra is.|

Szerveroldali kapu minden útvonalon: telepítés után Vendég → belépés, User → 403, Admin jogosult. CSRF kötelező, hibája 403; tiltott metódus 405, ismeretlen mező 400, hiányzó cél 404, elavult állapot vagy védett művelet 409, hibás űrlap mezőhibával újra, siker után átirányítás. Minden módosítás frissen ellenőrzött szereppel, állapottal és célverzióval történjen. Saját inaktiválás/törlés után kijelentkezés. SQLite-on az írásokat már a számlálás előtt sorosítani kell, önmagában a select_for_update nem elég. Utolsó aktív Admin lefokozása, inaktiválása vagy törlése tilos. Törléskor az Account, saját FarmerProfile, számlaszámok és minden hozzá tartozó függő rekord, függő link együtt tűnik el; más fiók és SetupReservation nem változik. Régi munkamenet reaktiválás után sem éledhet fel (pl. munkamenet-verzió).

A /belepes/regisztracio/ inaktív címnél az adott fiókhoz reaktiválást kér, nem módosít nevet, szerepet vagy jelszót. Az aktív, ismeretlen, inaktív és már függő cím esete kívülről egységes. Meghívás meglévő címre nem hoz létre másolatot; az Admin használja a sor műveletét. A /meghivas/<str:token>/ meglévő aláírt folyamatában külön cél: új fiók, visszaállítás, reaktiválás. A régi meghívások új fiók célúak maradnak. Meglévő fióknál kötés a konkrét rekordhoz, címhez, célhoz és állapotverzióhoz. Címenként egy élő link, ismétlés nem hosszabbít; lejárat kiadáskor rögzített invite_hours (alap 24 óra), határpillanattól érvénytelen. Sikertelen helyi levélírás ne hagyjon új beváltható linket vagy zárolt címet.

GET nem módosít. Csak kijelentkezve, érvényes linkkel, CSRF-es POST és kétszer egyező, legalább 8 karakteres, nagybetűt és számot tartalmazó jelszóval lehet befejezni. Újraellenőrzés, egyszeri felhasználás és módosítás atomikus. Új User és reaktivált fiók belép, aktív jelszó-visszaállítás után új belépés kell, régi munkamenet megszűnik. Érvénytelen linknél egységes magyar hiba és új kérés lehetősége, másik bejelentkezett fiók nem cserélhető le. Marad no-store, no-referrer, helyi PrivateFileBackend.

**C – R3.** GET /profil/ üres űrlap vagy mentett nézet Szerkesztés gombbal; GET /profil/?szerkesztes=1 előtöltve. POST /profil/ külön létrehozás és verziózott módosítás, hiányzó szerkesztési szándék nem írhat felül. Ütközés 409 újratöltési lehetőséggel, Mégse nem ment. Tulajdonos kizárólag request.user, idegen azonosító vagy fájl 400. A gazda/models.py, forms.py, views.py és gazda/templates/gazda/profile.html meglévő tíz kötelező mezője változatlan. Az opcionálisak már első mentéskor is elérhetők, külön-külön üresre törölhetők; kitöltve a docs/NAVOnlineSzamla/OSA Schemas_v3/common.xsd teljes értékre alkalmazott korlátai érvényesek:

- Telephely: ország, irányítószám, település, többi címadat a lakcím megfelelő típusaival, egymástól függetlenül. Lakcímkártyaszám AtomicStringType8 (1–8).
- SimpleText50NotBlankType: statisztikai számjel, földműves nyilvántartási szám, személyi szám, TAJ, személyi igazolvány száma, jogosítvány, agrárkamarai azonosító, földműves bejegyző határozatszám, MVH/NÉBIH ügyfélazonosító, Felír azonosító, őstermelői igazolvány száma, NÉBIH tevékenység azonosító. Szövegként, vezető nullákkal.
- Nulla vagy több sorrendtartó bankszámlasor hozzáadással és eltávolítással, BankAccountNumberType (8-8 vagy 8-8-8 számjegy kötőjelekkel, illetve a séma szerinti 15–34 karakteres nemzetközi alak). Üres új sor nem adat. Profilhoz kötött gyermekrekordok kaszkádos törléssel; teljes mentés egy tranzakcióban. Hibánál sor- és mezőjelzés, a bevitt javítható adatok maradnak, az adatbázis nem változik.

Bővítő Django-migrációk: meglévő profilok opcionális értékei üresek, verziók induló értéke egységes, nincs kötelező visszatöltés. Profil hiánya nem akadálya a fiókhasználatnak, Admin-műveletnek vagy profilrögzítésnek. Profilfüggő műveletnél szerveroldali előfeltétel és hivatkozás a rögzítésre; új üzleti végpontot ezért ne készíts, ha nincs fogyasztó, a feltételt egységteszt igazolja.

**D – R4.** base.html és gazda/static/gazda/site.css: Főoldal; Felhasználói fiók / Gazdálkodói profil és Kijelentkezés; csak Adminnak Adminisztráció / Felhasználókezelés és Konfiguráció. Meghívás és törlés a Felhasználókezelés alatt. Látható szülőcímek, aktuális hely jelölése, aria-current az aktuális linken, látható fókusz. Nincs üres vagy jövőbeli menü. Verzió egyetlen forrása mair/settings.py MAIR_VERSION.

## Elfogadás

- [ ] **AC-01** Hibás űrlap, belépés, link, 400/403/404/405/409, CSRF, hibás Host, levélhiba és mesterséges 500 mind visszakereshető az ID-val; váratlan hibánál hely és verzió is pontos. **Automatikus, böngészőben egy űrlaphiba és 404.**
- [ ] **AC-02** Egyedi próbajelek a kérésben és kivételben nem látszanak naplóban, konzolon, hibaoldal technikai részén vagy bizonyítékban. Forgatás, jogosultság és írási hiba melletti tartalék napló működik. **Automatikus és szemle.**
- [ ] **AC-03** Admin szűr, üres állapotot lát, meghív, másik szerepét mindkét irányban módosítja; a következő kérés már az új jogosultságú. Vendég és User közvetlen GET/POST-tal sem kezelhet fiókot. **Automatikus és böngésző.**
- [ ] **AC-04** Inaktiválás után régi munkamenet és helyes jelszó sem enged be. Admin és Vendég útján külön próbálva a kérés és GET nem aktivál, sikeres beváltás megőrzi az azonosítót, szerepet, nevet és profilt; régi munkamenet nem tér vissza. **Automatikus és böngésző.**
- [ ] **AC-05** Visszaállítás előtt a régi jelszó még jó, utána csak az új; ismételt, lejárt, manipulált, téves célú, törlés és azonos című újralétrehozás előtti link hatástalan. Két párhuzamos beváltásból egy siker; levélhiba után újrapróbálható. **Automatikus, sikerút böngészőben.**
- [ ] **AC-06** Mindhárom utolsóAdmin-tilalom közvetlen kéréssel is él. Két aktív Admin egyidejű, egymást kizáró műveleteinél legalább egy aktív marad, nincs részleges írás. **Automatikus, külön SQLite-kapcsolatokkal és szemle.**
- [ ] **AC-07** GET, Mégse, hibás vagy más célra szóló megerősítés nem töröl. Helyes megerősítés csak a cél teljes saját adathalmazát törli, másik profil érintetlen; kikényszerített köztes hibánál minden megmarad. **Automatikus, megszakítás és törlés böngészőben.**
- [ ] **AC-08** CSRF, tiltott metódus, mezőinjektálás, elavult jogosultság és idegen munkamenet nem okoz módosítást. Nyilvános válasz nem árulja el a cím állapotát. **Automatikus és szemle.**
- [ ] **AC-09** Profil nélkül létrejön a fiók; profilkapu előtte tilt, utána enged. Csak kötelezőkkel és valamennyi opcionális mezővel, két számlával is menthető, újratöltve pontos. **Automatikus és böngésző.**
- [ ] **AC-10** Javítás, opcionális érték ürítése, számlacsere és eltávolítás tartós. Hibás második sor, sémaszélek, hiányzó kötelező adat, párhuzamos létrehozás és elavult szerkesztés nem ír felül érvényes adatot. **Automatikus és böngészős javítás.**
- [ ] **AC-11** Két User és egy Admin egymás profilját vagy számlasorát azonosítóval sem látja és nem szerkeszti. Szintetikus régi profil, meghívás és fiók migráció után használható. **Automatikus és szemle.**
- [ ] **AC-12** Vendég, User és Admin menüje helyes; linkek, fókuszsorrend, címkék, hibák és gombok billentyűzettel is használhatók, nincs oldalszintű vízszintes görgetés vagy levágott művelet. **Asztali és mobil Chromium, kézi szemle.**
- [ ] **AC-13** A láblécben oldalanként egyszer 0.1.2-dev. MAIR-001–003 telepítés, belépés, kijelentkezés, konfiguráció, meghívás, önregisztráció, azonnali belépés, ütközés és linkvédelem regressziómentes; csak a dokumentált eltérések változhatnak. **Teljes teszt, böngésző és szemle.**

## Bizonyíték és kontroll

README szerinti környezetben minden futás előtt új ideiglenes könyvtáron belüli MAIR_DB_PATH, MAIR_MAIL_PATH és MAIR_LOG_PATH, új MAIR_SECRET_KEY és MAIR_SETUP_CODE, csak szintetikus adatok. A scripts/browser_check.py is elszigetelt naplót kapjon. Üres és külön, b6c8b5d sémájú szintetikus adatbázison migráció; utána:

~~~sh
python manage.py migrate --noinput
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$(mktemp -d)"
~~~

Elvárt: sikeres migráció, nulla rendszerhiba, nincs hiányzó migráció, teljes zöld regresszió és mindkét szélességen sikeres új utak. A fejlesztő a docs/tasks/MAIR-004-builder-handoff.md alatt adja meg a kódcommitot, parancsokat, eredményeket, AC-térképet, hiányokat és a visszaállítás próbáját. Csak kitakart bizonyíték a docs/evidence/MAIR-004/ alatt, nyers napló, levél, URL-token, adatbázis vagy titok nélkül.

A független ellenőr tiszta próbakörnyezetben ismételje meg különösen az ID-visszakeresést és szivárgáspróbát, párhuzamos Admin-műveleteket, linkbeváltást, törlést, profilizolációt és mobil útvonalakat; nézze át a módosított tesztelvárásokat is. Tervezéskor alkalmazásteszt nem futott. A szülőterv későbbi döntései nem blokkolják ezt a kört; szerződésváltozás csak indokolt, verziózott terv- és AC-frissítéssel.
