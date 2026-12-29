# MAIR-002 – A meghívott User első jelszava – független felülvizsgálat

- **Döntés: Pass for next gate – továbbadható emberi átvételre.**
- **Alap:** [MAIR-002 v1.0](MAIR-002.md), [MAIR-B02 v1.0](../product/brief-MAIR-002.md) @ `fea2ffe46664b9f2bc1d79352868703edcec5010`. A két dokumentum az átadásig változatlan. PR #1: `f9a735085ea7a8ff723469b07d0109c7c346b06a:docs/product/requirements.md` (javaslat).
- **Vizsgált ág és kód:** dev/mair-round1 @ `f2c4598871d0edba351632173ea1effc1248ace2`; [fejlesztői átadás](MAIR-002-builder-handoff.md) @ `f9cc9ebea81a8831f4b8bad8df7a4beeee80af4e` (csak dokumentáció és bizonyíték).
- **Ellenőr:** web-reviewer, 2026-12-29.
- **Környezet:** helyi Debian, Python 3.13.5, Django 5.2.20, fájlalapú SQLite, headless Chromium 156.0.8078.159, 360×900 és 1280×900. Kizárólag szintetikus fiókok és profilok.

## Döntési összefoglaló

A címzett maga állítja be a jelszavát, külön lép be, és csak saját profilját éri el. Két egyidejű beváltásból egy sikerült; a pontos lejárati határon már nem keletkezett fiók. Nem találtam blokkoló eltérést. A következő döntés az emberi átvevőé; ez nem beolvasztási vagy telepítési engedély.

## Elfogadási feltételek

| Feltétel | Állapot | Független bizonyíték | Észrevétel |
|---|---|---|---|
| AC1 | Igazolt | Egyetlen alkalmazásérték: mair/settings.py:11 → context_processors.py → base.html. Mindkét szélességen egyszeri, pontos 0.1.0-dev a vizsgált láblécekben. | — |
| AC2 | Igazolt | 24 órás alapérték, 1 órára mentve újraindítás után is megmarad. Üres, tört, nulla, negatív és túl nagy érték nem menthető, 2147483647 igen. Mindkét adminoldal: vendég átirányítva, User 403, Admin CSRF nélkül 403. | — |
| AC3 | Igazolt | Név és normalizált cím; tiltott mezők, foglalt cím és élő meghívás nem eredményeznek új levelet. Siker: egy címzett, egy helyi abszolút link, még nincs új fiók. | — |
| AC4 | Igazolt | Ismételhető GET, hibás jelszó javítható. Siker után aktív User, ellenőrizhető hash, külön belépés. Ismeretlen, módosított, lejárt és felhasznált meghívó: egységes magyar 400 érvényes CSRF mellett. Hiányzó CSRF vagy idegen Origin: 403. | — |
| AC5 | Igazolt | Külön célra aláírt UUID, UTC idő, rögzített óraszám. 24→1→2 beállítás mellett az első két link saját határa előtt 1 µs-mal 200, a határon 400. Újrakiadáskor új UUID. Két szinkronizált POST: 302 + 400, egy User, nulla függő meghívó. | — |
| AC6 | Igazolt | 0700 könyvtár, statikus cél elutasítva, alapkönyvtár Gitből kizárva. OSError és nulla befogás esetén visszagörgetés; nincs hálózati tartalék. no-store, no-referrer; nyers út nem szerepelt a vizsgált szervernaplóban. | R1 |
| AC7 | Igazolt | Üres DB telepítőkapuja és első Admin levél nélkül, utána 404. Szintetikus 0001-adatbázis másolatán migráció után változatlan fiókok és profilok, mindkét belépés működik. Üres User-profil, irányítószám-próbák, kétirányú profilizoláció és kijelentkezés utáni munkamenetpróba sikeres. | — |

## Megállapítások

### R1 – Alacsony, nem blokkoló üzemeltetési kockázat

A nyers meghívóút elrejtése előírás, a többi kérés elnémítása nem. A mair/settings.py:57–67 mindhárom Django-naplózót (server, request, security) útvonaltól függetlenül NullHandlerre irányítja, továbbítás nélkül. A gazda/middleware.py:31–33 csak meghíváskérésre ad maszkolt INFO eseményt. Így például a profiloldal 500-as hibájának kivizsgálásához ezek a naplók nem adnak támpontot. **Fejlesztő:** élesítés előtt vezessen be útvonalat és kérésadatot nem tartalmazó hibajelzést; tesztelje együtt a hibajelzés meglétét és a nyers meghívóút hiányát.

## Elvégzett ellenőrzések

A kódot `git archive f2c4598` alapján külön ideiglenes könyvtárban futtattam, friss futtatási kulccsal és külön MAIR_DB_PATH, MAIR_MAIL_PATH értékekkel. Az ideiglenes adatbázisok, levelek, képek és naplók nem részei a commitnak.

| Parancs vagy próba | Eredmény |
|---|---|
| `git diff --check fea2ffe f2c4598`, a változások és az átadás összevetése | Rendben, a közvetlen User-létrehozást a terv szerint váltotta fel a meghívás. |
| `python manage.py migrate --noinput`, `python manage.py makemigrations --check --dry-run`, `python manage.py check` | 0001 és 0002 sikeres, nincs sémaeltérés, 0 jelzés. |
| `python manage.py test` | 16/16 sikeres, beleértve a másolaton végzett migrációt. |
| `python manage.py test gazda.tests.test_invitations.InvitationRaceTest` | Külön megismételve is 1/1 sikeres. |
| Saját Django shell-próba: már betöltött, egyórás meghívásra közvetlen consume_invitation hívás, a timezone.now pontosan a lejáratra rögzítve | InvalidInvitation; a feltételes törlés visszagördült, az eredeti rekord megmaradt, fiók nem jött létre. |
| `python scripts/browser_check.py --output "$d/browser"` | Mindkét szélesség sikeres, újraindítással, billentyűzetes kitöltéssel, címke-, fókusz- és túlcsordulás-ellenőrzéssel. |

## Korlátok és következő lépés

Más böngésző, fizikai mobil, külső CI, proxy és éles kézbesítés nem volt ellenőrizve. A gazda/middleware.py:39–54 speciális Origin-kezelése Fetch Metadata fejlécekre támaszkodik; a pozitív böngészős eredmény Chromiumra érvényes. A PR vendégkivételének értelmezése a brief szerinti, nem általános regisztráció. Jelszó-visszaállítás nem része a feladatnak. Kódváltozás esetén az érintett feltételeket az új SHA-n kell újraellenőrizni.
