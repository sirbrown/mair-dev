# MAIR-003 – Regisztráció a belépőoldalról és azonnali belépés

- **Állapot:** Ready · v1.0 · 2026-12-30
- **Szülő:** [MAIR-003 termékterv v1.0](../product/brief-MAIR-003.md), benne a rögzített követelményforrásokkal.
- **Felelős:** fejlesztő · elsőbbség: kötelező · függőség: MAIR-001, MAIR-002; kódalap 697d3d23a35a850f1550076cdfc193cb925087c9.
- **Cél:** első kör, 0.1.1-dev. A Vendég Admin közreműködése nélkül, helyben befogott levélből állít első jelszót, majd már Userként látja a saját főoldalát.

## Határok és szerződés

Vizsgálandó: mair/urls.py, mair/settings.py, gazda/{middleware,views,forms,invitations,mail,models,context_processors}.py, gazda/templates/, meglévő Django-tesztek, scripts/browser_check.py, README.md. Marad a Django, SQLite és a jelenlegi adatmodell. Nincs új API, üzleti modul, import, jelszó-visszaállítás vagy külső szolgáltatás. Csak helyi commit, nincs push, összeolvasztás, telepítés, valódi adat vagy külső levél. A local_start.sh érintetlen marad.

1. A telepítési kapu változatlan. Utána GET /belepes/ → „Regisztráció” → GET /belepes/regisztracio/ (üres űrlap, vissza a belépéshez). POST ugyanide: InvitationForm, kötelező name (1–150 karakter levágott szélekkel), email (érvényes, legfeljebb 254, szélek levágása, kisbetűsítés). Sem szerep, sem jelszó nem kérhető itt.
2. Érvényes szintaxisnál az issue_invitation közös szabályai érvényesek a /felhasznalok/uj/ Admin-úttal. Új vagy lejárt esetben új Invitation és egy helyi levél; foglalt vagy élő címnél nincs módosítás. Vendégnek mindegyikre azonos 302 → /belepes/, azonos egyszeri üzenet: „Ha a címre indítható regisztráció, a jelszóbeállító linket levélben küldtük el.” Adminnak megmarad a konkrét ütközési hiba. Befogási hibánál visszagörgetés, 200 és magyar újrapróbálási útmutató.
3. GET /meghivas/<token>/ csak megjelenít. POST: FirstPasswordForm, password és confirm_password egyezzen, legalább 8 karakter, egy nagybetű és egy szám minimum. A kiadáskor mentett invite_hours érvényes (1–2147483647 egész óra, alapérték 24); a határon már lejárt. A konfiguráció szövege mindkét célra utaljon. A tranzakcióban ismételt érvényességvizsgálat, egyszeri fogyasztás és kizárólag User mentése után Django login, 302 → /; nincs második jelszókérés. Hibás vagy lejárt link: egységes 400, új regisztráció vagy új Admin-meghívás lehetőségének leírása.
4. Bejelentkezett látogató az új űrlapon vagy beváltáskor GET/POST esetén 302 → /, fiókváltás és fogyasztás nélkül; más fiókhoz előbb ki kell lépni. Minden POST CSRF-védett (hibánál 403); váratlan mező vagy fájl 400, más HTTP-metódus 405 a két vendégűrlapon. Mezőhiba: 200, magyar javítási segítség, üres jelszómezők. Nincs kliensről megadható cél-URL.

## Elfogadási feltételek

- [ ] **AC-01 (R1)** Üres adatbázisnál a belépés, új űrlap és link is a /regisztracio/ telepítőre irányít. Hibás kód nem hoz létre fiókot, helyes kóddal csak az első Admin készül el; utána a telepítő 404. **Ellenőrzés:** automatikus és böngésző.
- [ ] **AC-02 (R1)** A link billentyűzettel elérhető, a visszalépés működik; üres, túl hosszú vagy hibás mezők jelölt hibával javíthatók, nincs levél vagy fiók. Címkék, látható fókusz, logikus sorrend és vízszintes görgetés nélküli megjelenés 360 és 1280 képpont szélességen. **Ellenőrzés:** automatikus és böngésző.
- [ ] **AC-03 (R2)** Új címre pontosan egy privát helyi levél érkezik a normalizált címzettnek, 127.0.0.1 és a helyi port használatával. Nincs még Account, profil vagy belépés. Szimulált írási hibából nem marad beváltható új link; ismétlés sikerül. **Ellenőrzés:** automatikus.
- [ ] **AC-04 (R2)** Admin és User foglalt címe, kevert betűméret, szóköz, dupla beküldés, párhuzamos kérés és a két indítási mód mindkét sorrendje esetén nincs második levél, névcsere vagy határidő-hosszabbítás. Az eredeti élő link használható marad; a vendégválasz nem különbözteti meg a címállapotokat. **Ellenőrzés:** automatikus, külön SQLite-kapcsolatokkal is.
- [ ] **AC-05 (R2)** Szabályozott órával: mindkét indításnál alapból 24 óra, Admin-módosítás után csak új linknél pl. 1 óra; közvetlenül előtte él, pontosan a határon és utána már nem. Lejárt helyett új kérhető, a régi nem éled fel. **Ellenőrzés:** automatikus.
- [ ] **AC-06 (R3)** Ismételt GET, eltérő, rövid, nagybetű vagy szám nélküli jelszó nem fogyaszt. Hamis, csonka, már felhasznált vagy GET és POST között lejárt token nem ad munkamenetet. Egyidejű két érvényes POST-ból csak egy hoz létre fiókot és léptet be, a másik 400. **Ellenőrzés:** automatikus.
- [ ] **AC-07 (R3)** Önkiszolgáló és Admin által meghívott címnél külön-külön helyes mentés után a főoldal és /profil/ az új Useré, jelszó csak kivonatként tárolt. Kijelentkezés után a link 400, rendes belépés működik. **Ellenőrzés:** automatikus és böngésző, külön vendégkörnyezetből.
- [ ] **AC-08 (R3)** Másik bejelentkezett fiók nem cserélhető le linkkel; kijelentkezés után a link még jó. CSRF, szerep-, azonosító- és fájlbeküldés, tiltott metódus a szerződés szerint elutasítva, mellékhatás nélkül. Marad no-store, a linknél no-referrer és naplókitakarás; titok nem kerül hibaoldalra. **Ellenőrzés:** automatikus és kódszemle.
- [ ] **AC-09 (R4)** Vendég a profilról, Admin-meghívásról és konfigurációról belépésre kerül; User az Admin-funkcióknál 403-at kap. Két User eltérő saját profiljának mentése és újraolvasása nem mutat vagy módosít idegen adatot. Admin továbbra is meghív és konfigurál. **Ellenőrzés:** automatikus és böngésző.
- [ ] **AC-10 (R4)** A mair/settings.py MAIR_VERSION az egyetlen futásidejű forrás; belépés, regisztráció, beváltás és belső oldalak láblécében egyszer látható a 0.1.1-dev. A korábbi tesztek megmaradnak, csak az itt módosított elvárásokat kell átvezetni. **Ellenőrzés:** szemle, teljes regresszió és böngésző.

## Bizonyíték és független felülvizsgálat

Külön ideiglenes MAIR_DB_PATH és MAIR_MAIL_PATH, új tesztkulcs és telepítői kód, kizárólag szintetikus címek. A meglévő helyi adatbázist és leveleket ne használd. A README szerinti környezetben, üres próbaadatbázison migráció után:

~~~sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python scripts/browser_check.py --chromium "$(command -v chromium)" --output "$(mktemp -d)"
~~~

Elvárt: nulla rendszerhiba, nincs hiányzó migráció, minden teszt és mindkét képernyőméret útjai sikeresek. A fejlesztő a docs/tasks/MAIR-003-builder-handoff.md fájlban rögzítse a pontos parancsokat, eredményeket, kódcommitot, AC-lefedést és hiányokat; csak kitakart bizonyíték kerülhet a docs/evidence/MAIR-003/ alá, nyers levél, link, süti, kód és adatbázis nem.

A független ellenőr tiszta próbakörnyezetben ismételje meg a két regisztrációt, a címütközést, a párhuzamos beváltást és a hozzáférési próbákat, ellenőrizze a tesztváltozásokat és a bizonyítékokat az AC-k ellenében. Tervezéskor ezek nem futottak. Nincs nyitott blokkoló döntés; eltérés esetén a szülőterv és az érintett AC-k verziózott módosítása szükséges, termékhatás esetén tulajdonosi döntéssel.
