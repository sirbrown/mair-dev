**REQ-001:**  
*Általános követelmények*

REQ-001-01. A projekt nyelve magyar, és egy webalkalmazás fejlesztésére irányul, amelynek neve: Mezőgazdasági Adatkezelő és Információs Rendszer. Rövidítve: MAIR.   
REQ-001-02. Várható terhelés: A weboldal csak néhány felhasználó számára készül, és célja a mezőgazdasági termelésre, a földterületekre és a pénzügyekre vonatkozó adatok tárolása, feldolgozása, összegzése és vezetői döntéshozatal támogatása.  
REQ-001-03. Elérhetőség: A weboldal elérhető az internet felől, ezért az adminisztratív és felhasználói funkciókat felhasználói fiókkal kell védeni.  
REQ-001-04. Architektúra: Az applikáció az adatok tárolásához adatbázist használ, és egy Raspberry Pi5 8Gb eszközön fut.   
REQ-001-05. Design: A webalkalmazás megjelenését web böngészőre és mobiltelefonra is optimalizálni kell.
REQ-001-06. A főoldalon kerülnek megjelenítésre a bejelentkezett felhasználó számára a saját gazdaságával kapcsolatban tárolt adatok alapján a következő statisztikai adatok:
- tárolt számlák darabszáma,
- a trárolt számlák bruttó végösszegének összegzett adata,
- a tárolt termőterületek darabszáma és összesített területi adata (ha, m2),
- a tárolt partnerek darabszáma.
A bruttó összeget a forintos fejlécértékből, csak nem törölt számlákra számoljuk. Módosító és érvénytelenítő (stornó) okirat esetén a módosító, illetve érvénytelenítő számla és az eredeti adatait együtt kell figyelembe vennit, tekintettel arra, hogy a módosítás/érvénytelenítés az eredeti számlával ellenétes előjellel tartalmazza a változást.
REQ-001-07. A felhasználói regisztrációhoz belépési azonosítóként a felhasználó email címét kell megadni, amely alapján a MAIR egyszer használatos, lejáró jelszóbeállító linket küld a megadott email címre. A jelszóbeállító link érvényességi idejét az Admin szintű user, órában, a konfigurációs felületen adhatja meg, alapesetben 24 óra. A regisztrációs folyamat akkor fejeződik be, amikor a felhasználó a link alapján beállítja a jelszavát. A jelszó beállításával egyidejűleg a felhasználó bejelentkezik a rendszerbe.
REQ-001-08. A MAIR verziószámmal rendlekezik, amely egyetlen helyen van tárolva, továbbá a bejelentkezési oldalon és a belső oldalakon is megjelenik a láblécben. Példák a verzióra: 0.1.0-dev az első fejlesztői verzió, 0.1.0-rc az átvételre váró verzió, v0.1.0 pedig az átvett verzió. Inkrementálási szabályok:
- az első tag a fő verziószám, csak kivételes esetben, jelentős módosítások után emelkedik,
- a második tag a fejlesztési kör száma. Ugyanazon fő verziószám alatt minden körben egyel emelkedik, 1-ról indul.
- a harmadik tag a build szám: egy fejlesztési körön belüli új tesztváltozatok száma. A fejlesztési körön belül új tesztváltozatonként egyel nő, 0-ról indul.
REQ-001-09. A MAir-ban valamennyi fáj feltöltése útján történő adatbetöltésre vonakozóan alapelv, hogy fájlonként teljes siker vagy nulla adatváltozás lehetséges. A hibalista nevezze meg a munkalapot, sort, mezőt és okot. A feltöltött fájl törlése ne törölje a már importált számlákat.
REQ-001-10. A MAIR visszakereshető alkalmazáshibanaplót vezet valamennyi várt és váratlan hibáról. amely tartalmazza a hiba technikai okát is, valamint a szerver- és biztonsági hibákat is. A váratlan hibáknál rögzíti az időpontot, a MAIR verzióját, az érintett műveletet, a hiba típusát és a kódbeli helyét. A felhasználó egy hibaazonosítót kap, amellyel visszakereshető az eset anélkül, hogy jelszót, teljes meghívólinket vagy űrlapadatokat kellene naplózni.

**REQ-002**:  
Funkció: Felhasználókezelés  
Helye a menüstruktúrában: Adminisztráció / Felhasználókezelés  
Jogosultsági szint: Admin  
Leírás:   
A weboldal 3 felhasználói jogosultsági szintet különböztet meg:

1. Vendég / Guest  
2. Felhasználó / User  
3. Rendszergazda / Administrator (Admin)

Amennyiben a weboldal még nem rendelkezik regisztrált felhasználóval, akkor az első betöltéskor új felhasználó regisztrációját kéri, amely Admin szintű. Ekkor az email cím mellett a jelszót kétszer kell megadni.  Amíg ez nem történik meg a webalkalmazás egyetlen funkciója sem használható. Az első regisztrációhoz egyszer használatos telepítői kód szükséges.  
A web applikációban regisztrált felhasználói bejelentkezés hiányában kizárólag Vendég jogosultsággal használhatók a funkciók.  

Az Admin szintű felhasználó számára elérhető az adminisztrációs felület, amelynek egyik funkciója a felhasználókezelés.

REQ-002-01. Az Admin szintű felhasználó mindenhez hozzáférhet, amihez a User és a Guest. A User szintű felhasználó mindenhez hozzáférhet, amihez a Guest.
REQ-002-02. Az applikáció a következő adatokat tárolja a felhasználóról (felhasználói profil): név, email cím, jelszó, felhasználói szint (User vagy Admin). 
REQ-002-03. A Vendég típusú felhasználó kizárólag a bejelentkezési oldalt tekintheti meg. A Vendég típusú felhasználó elindíthatja a User szintű regisztrációját a bejlentkezési oldalról és be is fejezheti azt a REQ-001-07. követelménynek megfelelően. 
REQ-002-04. A jelszó követelmény: minimum 8 karakter hosszúságú, melyből legalább egy nagybetű és legalább egy szám.
REQ-002-05. Az utolsó aktív Admin fiókja nem törölhető, jogosultsága nem csökkenthető.
REQ-002-06. Jelszó visszaállítás esetén egyszer használatos, lejáró jelszóbeállító linket küld  a rendszer az email címre.A jelszóbeállító link érvényességi idejét az Admin szintű user, órában, a konfigurációs felületen adhatja meg, alapesetben 24 óra. 
REQ-002-07. A felhasználói profil végleges törlése esetén a profilhoz kapcsolt gazdálkodó profil, és az ezekhez kapcsolt valamennyi adat véglegesen törlődik a rendszerből. Végleges törlést csak Admin szintű felhasználó indíthat.
REQ-002-08. Az Admin szintű felhasználó a Felhasználókezelés menüpontban az alábbi tevékenységeket véhezheti:
- beállíthatja más felhasználó jogosultsági szintjét,   
- jelszó visszaállítást kezdeményezhet,  
- új felhasználót hívhat meg,
- aktív és inaktív felhasználók listázása,
- profil reaktiválása és inaktiválása (törlése),
- profil végleges törlése.
Ezen a felületen a felhasználók listájának sorai a következő adatokat és gombokat tartalmazza:
- felhasználó email címe,
- felhasználó neve,
- jogosultsági szintje,
- fiók státusza (aktív / inaktív)
- jelszóvisszaállítás kezdeményezése gomb,
- inaktiválás kezdeményezése gomb,
- végleges törlés kezdeményezése gomb.
REQ-002-09. Inaktivált fiókba bejelentkezést a MAIR elutasítja, arra csak reaktiválást követően kerülhet sor. Inaktivált fiókhoz tartozó email címre új regisztráció indítása reaktiválja a fiókot.


**REQ-003:**  
Funkció: Számlaadat import  
Helye a menüstruktúrában: Adózás / Számla import  
Jogosultsági szint: User

Ez a funkció bevallások kitöltéséhez és egyéb pénzügyi kimutatások elkészítéséhez szükséges számlaadatok megszerzését szolgálja. 

Az importálás történhet a Nemzeti Adó- és Vámhivatal Online Számla rendszeréből exportált .xlsx fájok feltöltésével vagy API M2M adatkapcsolat útján.

REQ-003-01. Számlaadatok

A MAIR a saját adatbázisában az alábbi számlaadatokat tárolja:

* Fejlécadatok közül:  
  * Számla sorszáma  
  * Számla kelte  
  * Teljesítés dátuma  
  * Számla pénzneme  
  * Alkalmazott árfolyam  
  * Eladó adószáma (törzsszám)  
  * Eladó adószáma (ÁFA-kód)  
  * Eladó adószáma (megyekód)  
  * Eladó neve  
  * Eladó országkódja  
  * Eladó irányítószáma  
  * Eladó települése  
  * Eladó többi címadata  
  * Vevő adószáma (törzsszám)  
  * Vevő adószáma (ÁFA-kód)  
  * Vevő adószáma (megyekód)  
  * Vevő neve  
  * Vevő státusza  
  * Vevő közösségi adószáma  
  * Vevő harmadik országbeli adószáma  
  * Vevő országkódja  
  * Vevő irányítószáma  
  * Vevő települése  
  * Vevő többi címadata  
  * Eredeti számla száma  
  * Módosító okirat kelte  
  * Módosítás sorszáma  
  * Számla nettó összege (a számla pénznemében)  
  * Számla nettó összege (forintban)  
  * Számla ÁFA összege (a számla pénznemében)  
  * Számla ÁFA összege (forintban)  
  * Számla bruttó összege (a számla pénznemében)  
  * Számla bruttó összege (forintban)  
  * Fizetési határidő  
  * Fizetési mód  
  * Kisadózó jelölése  
  * Pénzforgalmi elszámolás jelölése  
  * Számla típusa  
      
* Tételadatok közül:  
  * Számla sorszáma  
  * Vevő adószáma (törzsszám)  
  * Vevő neve  
  * Eladó adószáma (törzsszám)  
  * Eladó neve  
  * Tétel sorszáma  
  * Módosítással érintett tétel sorszáma  
  * Módosítás jellege  
  * Megnevezés  
  * Mennyiség  
  * Mennyiségi egység  
  * Egységár  
  * Nettó összeg (a számla pénznemében)  
  * Nettó összeg (forintban)  
  * Adó mértéke  
  * Áfamentesség jelölés  
  * Áfamentesség esete  
  * Áfamentesség leírása  
  * ÁFA törvény hatályán kívüli jelölés  
  * ÁFA törvény hatályon kívüliségének esete  
  * ÁFA törvény hatályon kívüliségének leírása  
  * Adóalap és felszámított adó eltérésének esete  
  * Eltérő adóalap és felszámított adó adómérték, adótartalom  
  * Belföldi fordított adózás jelölés  
  * Áthárított adót tartalmazó különbözet szerinti adózás  
  * Áthárított adót nem tartalmazó különbözet szerinti adózás  
  * Különbözet szerinti adózás  
  * ÁFA összeg (a számla pénznemében)  
  * ÁFA összeg (forintban)  
  * Bruttó összeg (a számla pénznemében)  
  * Bruttó összeg (forintban)  
  * ÁFA tartalom  
  * Előleg jelleg jelölése  
  * Tétel árfolyam  
  * Tétel teljesítés dátuma  
  * Nincs felszámított áfa az áfa törvény 17\. § alapján

A gazdálkodói profil, számlaszám  és adószám együttese kulcsadat, vagyis nem lehet az adatbázisban két olyan számla, amelynek megegyezik a számlaszáma és az kiállító (bejövő számlák esetén az eladó) adószáma és ugyanazon gazdálkodói profilhoz van megadva.

Az azonos számlaszámon és kiállítói adószámon az adatkapcsolat vagy állomány feltöltés útján később ugyanazon gazdálkodói profillal importált adatok felülírják a már meglévő adatokat.

REQ-003-02. Számlaadatok letöltése API hívás útján:

A rendszer működését és az adatkapcsolatot a következő .pdf formátumú felhasználói kézikönyvek és dokumentumok írják le:

* docs\\NAVOnlineSzamla\\Online Számla Felhasználói kézikönyv\_3.35.pdf  
* docs\\NAVOnlineSzamla\\Online\_Szamla\_interfesz specifikacio\_HU\_v3.0\_2026\_08\_11.pdf  
* docs\\NAVOnlineSzamla\\API\_GW\_interfesz\_specifikacio\_v0.4.pdf

A rendszer Web Alkalmazás Leíró állománya: docs\\NAVOnlineSzamla\\application\_v3.wadl

Valamennyi számlaadatra vonatkozó követelmény és a NAV Online Számla rendszerrel történő adatkapcsolat  sémadefinícióiban találhatók, amelyek:

* docs\\NAVOnlineSzamla\\OSA Schemas\_v3\\invoiceData.xsd  
* docs\\NAVOnlineSzamla\\OSA Schemas\_v3\\invoiceBase.xsd  
* docs\\NAVOnlineSzamla\\OSA Schemas\_v3\\common.xsd  
* docs\\NAVOnlineSzamla\\OSA Schemas\_v3\\invoiceApi.xsd  
* docs\\NAVOnlineSzamla\\OSA Schemas\_v3\\invoiceAnnulment.xsd

A User kezdeményezheti az API kapcsolat útján történő adatimportot. A User ehhez megadja azt az időintervallumot (dátumokat), amely tartalmazza az importálandó számlák kiállítási dátumát. A User által megadott időintervallum kezdő és végdátuma is beleszámít az importálás cél intervallumába. 

A MAIR a kapott teljes, eredeti válaszállományt változatlanul, visszakereshetően tárolja, a séma/verzió, lekérdezési időpont és azonosítók megőrzésével. Az alkalmazás által használt mezők ebből külön feldolgozhatók; a feldolgozás nem helyettesítheti az eredeti adat megőrzését. 

REQ-003-03. Számlaadatok feltöltése állományokból:  
A számlaadatok .xlsx formátumban is feltölthetők, amelyek a NAV Online számla alkalmazásából exportálhat ki a felhasználó.   
Valamennyi feltöltött fájlt változatlanul, visszakereshetően tárolni kell a feltöltés időpontjának megőrzésével.   
A felhasználó ezen a felületen listázhatja és törölheti a feltöltött állományokat. Az állomány törlése nem jelenti a belőle importált számlák törlését. A feltöltött állomány vagy állományok kijelölése után a felhasználó egy külön gombnyomással importálhatja az adatok az adatbázisba. 

Az excel fájl két sheet-et tartalmaz, az egyik neve “Fejléc adatok”, a másiké “Tétel adatok”.

Magyarázat:  
Decimális szám: fix- vagy lebegőpontos ábrázolású szám  
“n/a”: nincs adat, a renszer ezt hiányzó értékként tárolja

A tételsorokat és fejléc adatsorokat a számla sorszáma és a számla kiállítójának adószáma (törzsszáma) köti össze. Egy fejléc egy számla, mint számviteli bizonylat fő adatait tartalmazza, és egy számlához egy vagy több tételsor tartozhat.

Minta excel fájl elérhetősége:  
docs\\NAVOnlineSzamla\\ListaExport\_20261207204555\_77976206\_BE\_TELJES.xlsx

REQ-003-04. Adatforrással kapcsolatos egyéb követelmények  
Az adatkapcsolat és állomány feltöltés útján csak a bejövő számlák letöltése történik.

REQ-003-05. Importált számlák listázása

Az importált számlák a MAIR-ban listázhatóak, az egyes adatmezők szerint sorba rendezhetőek és kereshetőek. A User az importált számlákat törölheti. Egy számla törlése nem jelenti a számla adatbázisból való törlését, csak a “Törölt” (isDeleted) mező beállítását.   
Amennyiben egy számla törölt jelölésű, és egy User által indított import-ban szerepel a számla (számlaszám és a számla kiállítójának adószáma egyezik), akkor a törölt jelzést az alkalmazás eltávolítja, és a számla adatai az import adatokkal felülíródnak.

REQ-003-06. A számlatörzs valamennyi adata meglévő gazdálkodói profilhoz kötött, anélkül a számla import funkció nem használható. Amennyiben a bejövő számlákon a vevő adószáma nem egyezik meg a gazdálkodói profilban tárolttal, ezt egy figyelmeztető üzenet jelzi a felhasználónak, az importálást azonban el kell végezni, ha azt más hiba nem akadályozza.

REQ-003-07. Az azonos számla teljes tétellistáját cserélje le a rendszer, ne maradjanak régi sorok. A partner kézzel javított adatait viszont ne írja felül automatikusan. Hiányzó, valódi nulla és „Nem” érték között maradjon különbség.

**REQ-004:**  
Funkció: Mezőgazdasági ingatlanok alapnyilvántartása  
Helye a menüstruktúrában: Adminisztráció / Mezőgazdasági ingatlanok alapnyilvántartása  
Jogosultsági szint: Admin  
Leírás:   
A MAIR funkcióihoz szükség van a gazdaságban lévő termőföldek, erdők és egyéb, hasznosítás alatt álló ingatlanok fő adatainak nyilvántartása. Az adatok forrása az állami ingatlan-nyilvántartás, az adatokat az Admin szintű felhasználó tölti fel. Az ingatlan alapnyilvántartás, mint törzsadat nyilvántartás, közös a MAIR valamennyi felhasználója között, nem kötődik felhasználói profilhoz, hanem valamennyi felhasználó által használható adathalmaz.

A MAIR tartalmazza egy ingatlanra vonatkozóan az ingatlan-nyilvántartás szerinti leíró (alap) adatokat, amelyek:

- település,  
- fekvés (pl. belterület, külterület stb.),  
- helyrajzi szám,  
- művelési ág,  
- terület (ha,m2),  
- kataszteri tiszta jövedelem (aranykorona-érték, korona és fillér bontásban),

Az adminisztrátor által felvitt ingatlanok alapadatai képezik a termőterületek nyilvántartásának alapját. A User a termőterületek nyilvántartásba vétele során az Admin által felvitt ingatlanok közül választhatja ki azokat, amelyeket a saját gazdaságában termőterületként használ. 

REQ-004-01. Az Admin az ingatlanokat kezelheti, vagyis ingatlanokat adhat hozzá, a meglévők adatait listázhatja, módosíthatja, vagy ingatlanokat törölhet.  
REQ-004-02. Tömeges feltöltés: Az Admin egy excel táblázat feltöltésével egyidejűleg több ingatlan adatait felviheti a rendszerben. Egy ingatlan kulcsadata a település és helyrajzi szám együttese. Ha a tömeges feltöltésben olyan ingatlan szerepel, amelynek a település és helyrajzi szám alapján már szerepel a MAIR-ban, akkor annak az adatait a feltöltés felülírja.  
REQ-004-03. Egy ingatlan felviteléhez valamennyi leíró adat kötelező.

Minta import fájl: docs\\product\\Ingatlan\_alap\_import.xlsx

**REQ-005:**  
Funkció: Mezőgazdasági termőterület nyilvántartása  
Helye a menüstruktúrában: Gazdaság / Termőterületek nyilvántartása  
Jogosultsági szint: User  
Leírás: 

A User által kezelt termőterületek nyilvántartása az Admin által létrehozott ingatlan alapnyilvántartásra épül. 

REQ-005-01. A User kezelheti a termőterületek nyilvántartását

A User hozzáadhat új termőterületet, a meglévőket kereshető módon listázhatja, az adatait módosíthatja vagy törölheti.

Új termőterület hozzáadása során a User kiválasztja a rendszerben már szereplő, Admin által felvitt alapnyilvántartásból a termőterületet tartalmazó ingatlant, és megadja hozzá a tábla (több termőterületet magában foglaló területi egység) elnevezését, amely  a gazdálkodó által adott tetszőleges elnevezés. 

Egy ingatlanhoz legalább egy használati időszakot rögzíteni kell, amely az alábbi adatok megadását jelenti:

* jogcím: tulajdon vagy haszonbérlet  
* használatba adó neve (haszonbérlet esetén kötelező, partner nyilvántartásból választható)  
* használat kezdete (dátum, kötelező)  
* használat vége (dátum, haszonbérlet esetén kötelező)  
* használat aránya (értéke legfeljebb 1, tört számban adható meg, pl. 32/165, megadása kötelező)

Egy helyrajzi szám - település páros többször szerepelhet a ugyanazon gazdálkodó profil használati nyilvántartásban, de ugyanazon helyrajzi szám - település pároshozhoz nem lehet átfedő használati időtartamot rögzíteni egy gazdálkodói profilon belül. A használat időtartamába a kezdő és végdátumok beletartoznak.

REQ-005-02. Gazdálkodói profilhoz kötöttség

Az ingatlanhasználati adatok egy gazdálkodói profilhoz tartoznak, adott gazdálkodói profil alatt felvitt használati adatok csak annál a profilnál kerülnek felhasználásra, ahol azokra az implementált funkciók alapján szükség van.

REQ-005-03. Termőföldek listázása

A termőföldek ezen a felületen a User által megadott dátumra vonatkozóan listázhatóak, amely listában a dátum szerint jelennek meg a használati jogcímekre vonatkozó adatok. Amennyiben a User által megadott dátumon nincs tárolt használati jogcím, akkor az adott ingatlan a listában nem jelenik meg. 

REQ-005-04. Tömeges feltöltés

A használatra vonatkozó adatok excel fájlból tölthetők fel.  
Minta excel fájl: docs\\product\\Termőföld\_használati\_import.xlsx

**REQ-006**:  
Funkció: Mezőgazdasági gázolaj-felhasználás jövedéki adójának visszaigénylésével kapcsolatos adóbevallás 
Helye a menüstruktúrában: Adózás / Gázolaj jövedékiadó visszatérítés  
Jogosultsági szint: User  
Leírás: A webalkalmazás egyik adózással kapcsolatos funkciója a mezőgazdasági gázolaj visszatérítéshez kapcsolódó bevallás elkészítése állományokban feltöltött vagy adatkapcsolat útján letöltött számla adatok alapján. Ez a funkció csak regisztrált felhasználó (User) számára érhető el.

A bevallás neve: BEV\_J04. Információk a bevallással kapcsolatban:

- régi ABEV kitöltő programhoz használható nyomtatvány: [https\://nav.gov.hu/nyomtatvanyok/letoltesek/nyomtatvanykitolto\_programok/nyomtatvanykitolto\_programok\_nav/bev\_j04](https://nav.gov.hu/nyomtatvanyok/letoltesek/nyomtatvanykitolto_programok/nyomtatvanykitolto_programok_nav/bev_j04)  
- új, ONYA felületen kitölthető nyomtatvány (a MAIR a bevallás adatmezőrie vonatkozó követelményeket ezen dokumentum alapján állapítja meg): [https\://webnyk-public.nav.gov.hu/templatestore/usersmanual/BEV\_J04/32.9/BEV\_J04\_ONYA\_20260930.pdf?2.0.71](https://webnyk-public.nav.gov.hu/templatestore/usersmanual/BEV_J04/32.9/BEV_J04_ONYA_20260930.pdf?2.0.71)

A kitöltési útmutatók elérhetők itt is: 
- docs\\bev\_j04\\BEV\_J04\_ONYA\_20260930.pdf
- docs\\bev\_j04\\BEV\_J04\_Kitöltési\_útmutató\_ÁNYK.pdf


REQ-006-01. Bevallás létrehozása

A User megadhatja a bevallási időszakot a kezdő és záró év és hónap megadásával. A bevallási időszak éves, negyedéves vagy havi lehet (p. 2025.01-12 vagy 2025.01-03 vagy 2025.05-05). Ezt követően a User létrehozhatja a bevallást egy gombnyomással. Feltételek:

- ugyanazon bevallási időszakra nem hozható létre több bevallás,
- két bevallás között nem lehet átfedő bevallási időszak,
- egy bevallás csak akkor hozható létre, ha a gazdálkodói profilt a User létrehozta és a bevallási időszakra legalább egy, a feltételeknek megfelelő számlát és egy földterületet tartalmaz az adatbázis,
- a létrehozott bevallások gazdálkodó profilhoz kötöttek, a felhasználók nem láthatják másik gazdálkodó bevallásait.

A bevallás elkészítéséhez felhasználható számlatételeket a User kiválasztja a bevallási időszakra vonatkozóan a rendszerben tárolt számlák közül. A BEV\_J04 szerinti számlatípus (G, B, K, Z) kódját a User megadhatja, a kiválasztott számla alapesetben “G” típuskóddal kell figyelembe venni. A User ettől eltérő típust megadhat a kiválasztásnál. A kiválasztott számlatételek adatait használja fel a MAIR a bevallás kitöltéséhez.

A számla adómértékének megállapításához a számla kiállítási (számla kelte) dátumát kell figyelembe venni. 

A valorizált adómértékek és a mezőgazdaságban visszaigénylehető aómérték táblázata itt található: [https\://nav.gov.hu/ugyfeliranytu/adokulcsok\_jarulekmertekek/valorizalt-adomertekek/jovedeki-ado/ado-visszaigenyles/ado-visszaigenyles](https://nav.gov.hu/ugyfeliranytu/adokulcsok_jarulekmertekek/valorizalt-adomertekek/jovedeki-ado/ado-visszaigenyles/ado-visszaigenyles)

A bevallás kitöltéséhez a rendszerben tárolt ingatlan alapnyilvántartás adatait a használati adatbázissal együtt kell használni. Ha egy ingatlanhoz egy adott időszakra használat van rögzítve, akkor a használt területet az alapnyilvántartásban az ingatlanhoz tartozó területnek akkora hányada, mint amennyi a használathoz rögzítve van. Pl. ha az ingatlan 1 ha 6000 m2 területű, és ehhez 7/16-od használati arány van rögzítve, mint termőterület, akkor a ténylegesen használt terület (a termőterület) nagysága 0 ha 7000 m2. A bevallásban a gázolaj felhasználásához ezt a mezőgazdasági területnagyságot lehet használni.

A bevallás létrehozásakor a MAIR egy .xml formátumú fájlt hoz létre. Ezeket az állományokat a felhasználó kezelheti (lásd REQ-006-02.) és letöltheti (lásd REQ-006-03.).

Az .xml fájl előállítása:  
Az .xml fájl szerkezetére vonatkozóan általánosan a következő pdf tartalmaz leírást:  
docs\\ONYA\\nav\_nyomtatvanyok\_xml\_szerkezete.pdf

A bevalláshoz tartozó meződefiníciós fájl: docs\\bev\_j04\\BEV\_J04\_2026\_mdf.csv

A bevallásban teljes definíciója a következő fájlban található:  
docs\\bev\_j04\\NAV\_BEV\_J04\_40\_16.tem.enyk  
Ez tartalmazza a nyomtatványon található kalkulációkat és hibaellenőrzéseket is, valamint a hibaüzenetek szövegét.

A MAIR a bevallásban a használati nyilvántartás alapján szerepelteti a földterületeket és azok területi adatait.

Minta bevallás xml fájl: docs\\bev\_j04\\BEV\_J04.xml  
Ez az ONYA nyomtatványról készített adat export, ebben minta adatok szerepelnek és csak a xml felépítésének szemléltetésére szolgál.

Egy 2023. évre már az adóhatóságnak beadott bevallás XML állománya éles adatokkal: docs\\bev\_j04\\2023\_BEVJ04.xml
Ez az állomány éles adatokat tartalmaz, amely alkalmas a számítások és az összefüggések ellenőrzésére.


REQ-006-02. Bevallások kezelése  
Az elkészített bevallásokat a User elnevezheti és törölheti.

REQ-006-03. Bevallás adatok exportálása

A MAIR által előállított XML formátumú bevallást a felhasználó egy gombnyomással letöltheti.

REQ-006-04. Valamennyi bevallásadat gazdálkodói profilhoz kötött, meglévő gazdálkodói profil hiányában a bevallás funkció nem használható.

**REQ-007**:  
Funkció: Partnernyilvántartás  
Helye a menürendszerben: Adózás / Partnernyilvántartás  
Jogosultsági szint: User  
Leírás:  
A MAIR saját nyilvántartásban (adatbázisban) tárolja a REQ-003 követelmény alapján betöltött fejléc számlaadatokból a következőket:

* Eladó adószáma (törzsszám)  
* Eladó adószáma (ÁFA-kód)  
* Eladó adószáma (megyekód)  
* Eladó neve  
* Eladó országkódja  
* Eladó irányítószáma  
* Eladó települése  
* Eladó többi címadata

REQ-007-01. A partnernyilvántartásban egy partner csak egyszer szerepelhet, amely során az Eladó adószáma (törzsszám) oszlopot kell figyelembe venni, azaz ebben az oszlopban csak egyedi értékek szerepelhetnek. 

REQ-007-02. A User kezelheti a partnereket, azaz hozzáadhat, törölhet vagy módosíthatja az adatait.

REQ-007-03. A pertnernyilvántartás valamennyi adata gazdálkodói profilhoz kötött, a REQ-007-01 követelmény ugyanazon gazdálkodói profilhoz kapcsolt partenek között érvényes. 

**REQ-008**:  
Funkció: Gazdálkodói Profil  
Helye a menüstruktúrában: Felhasználói fiók / Gazdálkodói profil  
Jogosultsági szint: User  
Leírás:  
A gazdálkodói profil a felhasználóhoz tartozó adategyüttes, amelynek felhasználásával a MAIR a felhasználót gazdálkodóként azonosítja az állami szervek előtt.

A MAIR a gazdálkodói profilban tárolja azokat az adatokat, amelyek a gazdálkodót az állami szervek előtt azonosítják és amelyek felhasználásával a MAIR adatkapcsolatot kezdeményezhet állami informatikai rendszerekkel. 

A gazdálkodói profilt User vagy Admin szintű felhasználó hozzhat létre. Egy User vagy Admin szintű felhasználóhoz egy gazdálkodói profil tartozhat és fordítva, egy gazdálkodói profil csak egy User vagy Admin felhasználóhoz tartozhat. 

A következő adatokat tartalmazza (a : után a common.xsd sémadefiníció szerinti alkalmazandó formátum megnevezése szerepel):

* vezetéknév: SimpleText50NotBlankType  
* keresztnév: SimpleText50NotBlankType  
* adószáma (törzsszám): TaxpayerIdType  
* adószáma (ÁFA-kód): VatCodeType  
* adószáma (megyekód): CountyCodeType  
* lakcím országkódja: CountryCodeType  
* lakcím irányítószáma: PostalCodeType  
* lakcím települése: SimpleText255NotBlankType  
* lakcím többi címadata: SimpleText255NotBlankType  
* telephely országkódja: CountryCodeType  
* telephely irányítószáma: PostalCodeType  
* telephely települése: SimpleText255NotBlankType  
* telephely többi címadata: SimpleText255NotBlankType  
* Lakcím kártya száma: AtomicStringType8  
* Statisztikai számjel: SimpleText50NotBlankType  
* Földműves nyilvántartási szám: SimpleText50NotBlankType  
* Adóazonosító jel: TaxIdentificationNumberType  
* Személyi szám: SimpleText50NotBlankType  
* Számlaszám: BankAccountNumberType (1 vagy több megadása lehetséges)  
* TAJ: SimpleText50NotBlankType  
* személyi igazolvány szám: SimpleText50NotBlankType  
* jogosítvány: SimpleText50NotBlankType  
* Agrárkamarai azonosító: SimpleText50NotBlankType  
* Földműves bejegyző határozatszám: SimpleText50NotBlankType  
* MVH/NÉBIH ügyfélazonosító: SimpleText50NotBlankType  
* Felír azonosító: SimpleText50NotBlankType  
* Őstermelői igazolvány szám: SimpleText50NotBlankType  
* NÉBIH tevékenység azonosító: SimpleText50NotBlankType

Ezeken felül itt kell megadni a NAV Online Számla adatkapcsolathoz, valamin az ONYA / NAV M2M kapcsolathoz szükséges azonosítókat is.

Kötelező adatok, amelyek nélkül a gazdálkodói profil nem menthető: vezetéknév, keresztnév, adószám részei, lakcím részei, adóazonosító jel.

REQ-008-01. Felhasználói profil a gazdálkodói profil rögzítése nélkül is létrehozható, azonban a gazdálkodói profilt igénylő funkciók nem használhatók annak rögzítéséig. 
REQ-008-02. Gazdálkodói profil a bejelentkezést követően bármikor rögzíthető első alkalommal. A rögzítés sornán a kötelező adatokon felül megadható valamennyi egyéb, a gazdálkodói profilban tárolt nem kötelező adat is.
REQ-008-03. A gazdálkodói profil adatai rögzítést követően bármikor módosíthatóak.

**REQ-009**:  
Funkció: Felhasználói profil szerkesztése  
Helye a menüstruktúrában: Felhasználói fiók / Felhasználói profil  
Jogosultsági szint: User  
Leírás:  
A User ebben a menüpontban szerkesztheti az adatait, módosíthatja jelszavát, törölheti fiókját.  
Fiók törlése esetén a hozzá tartozó gazdálkodói profil is törlődik.  
Törlés esetén az adatok nem törlődnek az adatbázisból, csak a törölt (inaktív) jelzés kerül beállításra. Az Admin a törölt profilokat is látja és reaktiválhatja, illetve a végleges törlést is elvégezheti.  
Javaslat: a “felhasználói fiók” menüpont a felhasználói avatárra kattintással is elérhető.


**REQ-010**:  
Funkció: Konfigurációs felület  
Helye a menüstruktúrában: Adminisztráció / Konfiguráció   
Jogosultsági szint: Admin 
Leírás:
Az Admin a konfigurációs felületen tudja megadni a MAIR működését befolyásoló beállításokt.
A felületen beállítható:
- a lejáró jelszómódosító link érvényessége. Mértékegység: óra. Alapértelmezett: 24 óra.