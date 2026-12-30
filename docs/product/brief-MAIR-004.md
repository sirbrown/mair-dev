# MAIR-004 – Hibakeresés, fiókkezelés és gazdálkodói profil

**MAIR-004 / Ready / v1.0** · MAIR, tulajdonos: a megrendelő · első fejlesztési kör, cél: **0.1.2-dev**. Hely: docs/product/brief-MAIR-004.md, dev/mair-round1. Kódbázis: b6c8b5d420eaf8d040764a624515b4956919c93c (MAIR-003 után).

**Forrás és határ:** a tulajdonos mind a négy alábbi területet kérte. A docs/product/requirements.md összehasonlításának alapja b8a1cfd18b11de3412105d7684c573ea0d558bcb, mérvadó célja 93f7fb606e90f7de8b044b6c9bb6a7e7c1289ecb (git show <cél>:docs/product/requirements.md), nem a munkaágon lévő eltérő fájl. A követelményfájlt nem írjuk át. Előzmények: [első kör](brief.md), [MAIR-002](brief-MAIR-002.md), [MAIR-003](brief-MAIR-003.md).

## Eltérések, hatás és elvárt eredmény

|ID, prioritás|Minősítés és hatás|Megfigyelhető eredmény és ellenőrzés|
|---|---|---|
|R1 – kötelező, 001-10|Új keresztmetszeti követelmény. A nyers Django-naplók most el vannak nyomva; egyszerű visszakapcsolásuk titkokat fedne fel.|A felhasználó hibakódját az üzemeltető biztonságos helyi naplóban technikai okhoz köti, kezelt, váratlan, szerver- és biztonsági hibánál is. Automatikus próba és szemle, AC-01–02.|
|R2 – kötelező, 002-08/09|A régi felsorolás áthelyezése és pontosítása (hozzáadás helyett meghívás, konkrét sorok és gombok); új inaktív állapotkezelés. A változatlan 002-05/06/07 védelmet, visszaállítást és végleges törlést is most kell megvalósítani.|Admin az aktív és inaktív listából kezeli a teljes életciklust. Vendég igazolt címmel visszatérhet ugyanahhoz a fiókhoz. Automatikus és böngészős próba, AC-03–08.|
|R3 – kötelező, 008-01/02/03|Új explicit életciklus, nem új mezőjegyzék. A fiók profil nélkül ma is működik, de a profil csak egyszer írható, a választható adatok hiányoznak.|User és Admin később is felviheti, javíthatja és visszaolvashatja saját adatait. Migráció és elkülönítés ellenőrzése, AC-09–11.|
|R4 – kötelező, 002/003/004/005/006/008/009/010|A nyíl cseréje perjelre szerkesztési pontosítás, önmagában nem új funkció. A tulajdonos külön kérte a hierarchia láthatóvá tételét.|A már működő lapok csoportja és az aktuális hely asztalon és mobilon azonosítható. Böngésző és szemle, AC-12–13.|

## Meglévő megoldások és választás

- requirements.txt: Django 5.2.20. A mair/settings.py NullHandler és gazda/middleware.py kitakarás mellé szabványos Python naplózás, engedélyezett mezők és forgó fájl kerül. Adatbázishibánál is írható, nem igényel külső szolgáltatót vagy új naplófelületet. Hátrány: a keresés helyi, a tárhely korlátos.
- gazda/models.py: Account.is_active, admin/user, kisbetűs e-mail egyediség, Configuration.invite_hours, Invitation, egyszeri telepítés és FarmerProfile.owner már adott. A gazda/invitations.py és gazda/mail.py helyi folyamatát bővítjük. A Django admin staff-jogokat igényelne, az alap jelszó-visszaállítás nem kezeli együtt az inaktív fiókot és a célonkénti lejáratot; nem nyitunk második adminfelületet.
- gazda/views.py profile és gazda/forms.py bővítése, Django űrlapsor a számlákhoz, helyi common.xsd szerinti validálás. A jelenlegi létrehozási ütközés védelmét külön szerkesztési állapottal tartjuk meg. A gazda/templates/gazda/base.html és a meglévő CSS elég a csoportosításhoz; nincs új klienskeretrendszer.

## Tervezési döntések és kockázatok

A [feladat](../tasks/MAIR-004.md) tartalmazza az útvonalakat, hibákat és adatátmeneteket. A következők a helyi tesztváltozat biztonságos értelmezései, nem új tulajdonosi jóváhagyások:

- A 002-09 szerinti indítás csak a reaktiválási folyamatot indítja. Puszta címbeírás, Admin-kattintás vagy levélolvasó előnézete nem adhat hozzáférést. Azonos fiók, név, szerep és profil marad; így az inaktív Admin sem lesz új User. Ez visszatérést enged az igazolt cím birtokosának, nem végleges kitiltás.
- A végleges törlés visszafordíthatatlan. Az érintett és a következmények külön megerősítése, friss jogosultság- és utolsóAdmin-ellenőrzés, egyetlen tranzakció szükséges. A megosztott törzsadat nem fióktulajdon. A napló nem személyes auditarchívum.
- Kis létszám és Raspberry Pi: egyszerű szerveroldali lapok, korlátozott naplóméret, rövid SQLite-írások. Magyar feliratok, billentyűzet, mobil és hibatájékoztatás kötelező. Nincs SEO-, analitikai, külső levelezési vagy fizetős szolgáltatási feladat.
- Csak helyi, szintetikus próba. Bővítő migráció előtt külön próbamásolat; visszaút az előző kód és a hozzá tartozó próbaállapot együttes visszaállítása, nem adatvesztő visszamigrálás. Ez nem vonja vissza a valódi végleges törlést. Nincs telepítés.

## Sorrend és nyitott pontok

Egyetlen átadási egység: [MAIR-004](../tasks/MAIR-004.md). A: hibajelzés; B: erre épülő fiókéletciklus; C: saját profil, A után önállóan is készíthető; D: B és C navigációja, teljes regresszió. Mind a négy kell a tesztváltozathoz.

Kívül maradnak az üzleti modulok, statisztikák, REQ-009 saját fiókszerkesztés, új kapcsolatok és éles üzem. A REQ-008 név és séma nélkül említi a NAV Online Számla és ONYA/NAV M2M kapcsolati azonosítókat; ezek nem az alább hivatkozott, típusosan felsorolt profilmezők. Integráció előtt a tulajdonos dönti el a pontos azonosítókat, a titkok kezelését és a hozzáférést; addig nincs általános titokmező, és nem állítjuk a teljes integráció teljesítését. Élesítés előtt az üzemeltetővel tisztázandó a napló megőrzése, hozzáférése, külső webszerver kitakarása és a tényleges levélkézbesítés. Ezek a helyi körnek nem akadályai.

**Változásnapló:** v1.0 – első végrehajtható terv a négy kért területre; nem kiadási jóváhagyás. Termékhatású eltérést a tulajdonossal kell egyeztetni és az érintett AC-kkal együtt verziózni.
