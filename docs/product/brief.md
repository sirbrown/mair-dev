# MAIR – első két fiók és saját gazdálkodói profil

**MAIR-B01 · v1.0 · Ready · 2026-12-27** | Projekt: mair-round1, dev/mair-round1 | Hatókör: projektgazda.
Forrás: [követelmények](requirements.md) @ e9849f7b038a7a11d216648b216838c3a5fa183d és a projektgazda első körre adott szűkítése. Ez az első terv; nincs korábbi fejlesztési feladat.

## Cél és döntések

Üres helyi adatbázisból indulva az első Admin egyszeri telepítői kóddal regisztrál, belép, majd létrehoz egy Usert. Mindketten saját e-maillel és jelszóval lépnek be, saját profilt menthetnek, majd kijelentkezhetnek. Siker: két fiók, két újrabelépés után is megmaradó profil, nulla keresztirányú adathozzáférés.

Ideiglenes helyi fejlesztési feltételezés (nem jóváhagyott éles jelszóátadás): az Admin a User jelszavát is maga adja meg kétszer; nincs meghívó. A szerep funkciót engedélyez, nem idegen gazdaság elérését. Az első regisztráció az egyetlen kivétel a vendég belépési korlátja alól.

## Forrástérkép és változások (f426672 → e9849f7)

| Forrás | Besorolás és hatás | Kötelező ellenőrzés |
|---|---|---|
| REQ-001-01…05 | Meglévő: magyar, mobilon is használható, védett, adatbázisos webalkalmazás kevés felhasználóra; Pi 5 cél, internetes elérés később | AC6 |
| REQ-001-07 | Új: e-mail, kétszeri jelszó mindkét regisztrációnál | AC1–2 |
| REQ-002 leírás, -01, -02, -04 | Meglévő részfeladat: első Admin, User hozzáadás, szerepek, fiókadatok, jelszószabály | AC1–3 |
| REQ-002-03 | Módosult: vendégnek csak belépés, statisztika sem | AC3 |
| REQ-008 | Bővült: Admin is tulajdonos lehet; pontosított kötelező mezők, változatlan 1:1 kapcsolat | AC4–5 |
| Projektgazdai korlát | Saját profil mindkét szerepnél, kijelentkezés | AC3, AC5 |

**Halasztott változások:** saját statisztika (001-06), visszaállítás és végleges törlés (002-06/07), számlakulcs és újraimport (003), használati kulcs és tulajdon (005), bevallás elkészítése (006). Nem része továbbá más fiókkezelés, profilszerkesztés, opcionális mezők, NAV/ONYA, egyéb üzleti modul, telepítés vagy publikálás.

## Előzetes felmérés és műszaki döntés

A forrásverzióban csak dokumentáció és minták vannak, nincs újrahasznosítható alkalmazás, teszt vagy migráció. Helyben Python 3.13.5 érhető el. Választás: ingyenes [Django 5.2 LTS](https://www.djangoproject.com/download/) (támogatás 2028 áprilisáig, ellenőrizve 2026-12-27), szerveroldali sablonok, beépített hitelesítés, munkamenet és SQLite. Flask mellé külön fiókkezelés kellene; külső azonosításszolgáltató és külön adatbázis-szerver nem indokolt. Feltételezés: 64 bites Linux és támogatott Python a Pi-n; hardveres próba még nincs. SQLite kevés íróhoz elegendő, párhuzamos regisztráció külön tesztelendő.

## Átadás

Egyetlen P0 szelet: [MAIR-001](../tasks/MAIR-001.md), benne a szerződések, hibák, adatvédelem és próbák. Nincs előfeltétel-feladat vagy nyitott tulajdonosi döntés. Csak helyi fejlesztés, szintetikus adatokkal; tesztadatbázis újraépíthető, meglévő adatbázist nem törlünk. v1.0: induló alapállapot; eltérést indoklással, érintett AC-val és új verzióval kell rögzíteni, hatókörváltás előtt projektgazdai döntés kell.
