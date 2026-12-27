# MAIR-001 – Első Admin, User és két elkülönített gazdálkodói profil

**Ready · v1.0 · P0 · Felelős: fejlesztő** | [MAIR-B01 v1.0](../product/brief.md) | Nincs előfeltétel-feladat.
Kiindulás: [REQ-001, 002, 008](../product/requirements.md) @ e9849f7b038a7a11d216648b216838c3a5fa183d és [common.xsd](../NAVOnlineSzamla/OSA%20Schemas_v3/common.xsd).

## Eredmény és korlát

Az Admin felvesz egy Usert, majd mindkét fél önállóan létrehozza és visszaolvassa saját profilját. Csak ez az út készül el. Nincs nyilvános önregisztráció az első fiók után, lista, módosítás, törlés, visszaállítás, e-mail-küldés, opcionális adat, integráció, statisztika vagy éles üzem.

Új Django projekt a gyökérben: manage.py, alkalmazás, migrációk, sablonok, tesztek, requirements.txt (aktuális 5.2.x javítóverzió rögzítve), README helyi indítással és .gitignore. Modulnevek szabadok. Python 3.13, SQLite, csak 127.0.0.1; titok és adatbázis nem kerül Gitbe. Django auth e-mailes felhasználómodellel az első migrációtól, beépített jelszókezeléssel és munkamenettel. Az üzleti Admin nem Django superuser; nincs Django adminfelület.

## HTML-szerződés

- Üres telepítésen minden alkalmazásoldal a /regisztracio/ oldalra irányít, más művelet nem hajtható végre. GET űrlap, POST fiók + telepítői kód. A helyi indító környezetből adja meg a MAIR_SETUP_CODE titkot; hiányzó/üres konfiguráció esetén zárt állapot, magyar hiba. Hibás kód nem fogyasztja el a lehetőséget. Egy tranzakcióban egyedi, tartós foglalás és első Admin mentése; hiba esetén visszagörgetés. Siker → /belepes/; ezután a regisztráció GET/POST 404, újraindítás után is.
- Mindkét fiókűrlap: kötelező nem üres név (max. 150 karakter), érvényes e-mail (max. 254, körülvágva, kisbetűsítve, adatbázisban egyedi), két azonos jelszó (legalább 8 karakter, benne nagybetű és szám). A szerepet kizárólag a szerver adja. Adminisztráció → Felhasználókezelés: /felhasznalok/uj/ GET és POST csak Adminnak; új aktív User, siker után ugyanitt visszajelzés, Admin marad belépve. Usernek 403.
- Beállítás után / → /belepes/ vagy belépve /profil/. Vendég védett kérésre belépésre irányítva, írás nélkül. /belepes/ GET, POST e-mail + egy jelszó; általános hiba vagy siker → /profil/. /kilepes/ csak POST, munkamenet érvénytelenítése → /belepes/.
- Felhasználói fiók → Gazdálkodói profil: /profil/ GET saját adat hiányában létrehozó űrlap, különben csak saját adatok olvasása. POST létrehozás → GET ugyanitt. Adatbázisban egyedi, kötelező tulajdonos a munkamenetből; második mentés 409, nincs felülírás. Beküldött tulajdonos- vagy szerepmező 400, nincs idegen azonosítós útvonal.
- Minden írás CSRF-védett POST. Hibás űrlap: magyar mezőhiba, nincs részmentés, titok nem töltődik vissza. Védett válasz nem gyorsítótárazható; naplóba, URL-be ne kerüljön titok vagy profiladat.

## Profil – pontosan tíz kötelező szövegmező

Teljes mezőre, szerveroldalon, a fenti séma szerint; vezető nullák megőrzendők.

| Mező | XSD és ellenőrzés |
|---|---|
| Vezetéknév, keresztnév | SimpleText50NotBlankType, külön-külön 1–50, nem csak szóköz |
| Adószám: törzsszám, ÁFA-kód, megyekód | TaxpayerIdType: 8 számjegy; VatCodeType: 1–5 egy számjegy; CountyCodeType: 2 számjegy |
| Lakcím: országkód, irányítószám | CountryCodeType: [A-Z]{2}; PostalCodeType: `[A-Z0-9][A-Z0-9\s\-]{1,8}[A-Z0-9]` |
| Lakcím: település, többi címadat | SimpleText255NotBlankType, külön-külön 1–255, nem csak szóköz |
| Adóazonosító jel | TaxIdentificationNumberType: 10 számjegy |

Számjegy: 0–9. Nincs külső ellenőrzés.

## Elfogadás és bizonyíték

- [ ] AC1 (automata): üres adatbázis kapuja, hiányzó/hibás kód és hibás űrlap után nulla fiók; két párhuzamos érvényes kérésből pontosan egy Admin, nincs 500; ismétlés és újraindítás után is zárt.
- [ ] AC2 (automata): mindkét űrlapon hiány, eltérő jelszavak, 7 karakter, hiányzó szám/nagybetű, hibás e-mail elutasítva; szabályos 8 karakter elfogadva. Azonos e-mail más betűmérettel sem duplikálható. Admin Usert hoz létre, szerephamisítás és User közvetlen GET/POST sikertelen.
- [ ] AC3 (automata): vendégkorlát, hibás és sikeres belépés mindkét szereppel, CSRF nélküli írás tiltott, GET nem léptet ki, kilépés után a régi süti sem használható.
- [ ] AC4 (automata): mind a tíz mezőt egyenként kihagyva és formátumhatárokon tesztelve csak érvényes profil menthető; ismétlés nem módosít, újrabelépéskor az eredeti értékek látszanak.
- [ ] AC5 (automata + böngésző): két külön munkamenetben Admin és User eltérő próbaadatokkal. Az egyik mentése után a másik üres űrlapot lát. Mindkét irányban idegen URL, lekérdezési paraméter és hamisított POST sem olvas vagy ír idegen adatot; ellenőrizd a választesteket és mindkét adatbázisrekordot.
- [ ] AC6 (böngésző + kódvizsgálat): teljes út magyarul 360 és 1280 px szélességen, vízszintes görgetés nélkül, címkékkel, billentyűzettel és látható hibákkal; csak jelszóhash tárolódik, titok nem szivárog.

Fejlesztői bizonyíték: commit, tiszta helyi környezetből pontos parancsok és eredmények: python manage.py migrate, check, makemigrations --check --dry-run, test (mind sikeres, nincs hiányzó migráció), böngésző és próbajegyzőkönyv szintetikus adatokkal. A terv nem tesztjelentés.

**Reviewer:** külön ismételd meg a versenyhelyzetet fájlalapú SQLite-tal és a kétirányú izolációt; ellenőrizd az adatbázis-korlátokat, ne csak a menüt. Nincs nyitott döntés. Szerződésváltozás előtt MAIR-B01 és MAIR-001 verziózott módosítása szükséges.
