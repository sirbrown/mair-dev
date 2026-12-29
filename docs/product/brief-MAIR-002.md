# MAIR-B02 v1.0 – Első kör: meghívás és verziójelzés

**Fejlesztésre kész · egyetlen bővítés:** [MAIR-002 v1.0](../tasks/MAIR-002.md). Alap: [MAIR-B01](brief.md), [ellenőrzött MAIR-001](../tasks/MAIR-001-review-report.md) @ 40d7697. A korábbi dokumentumok történeti állapota megmarad.

## PR #1 – változás és hatás

Forrás: `docs/product/requirements.md`, alap `e9849f7b038a7a11d216648b216838c3a5fa183d` → javaslat `f9a735085ea7a8ff723469b07d0109c7c346b06a` (git show; nem beolvasztott követelmény). Csak ez a fájl változott a két verzió között.

| Besorolás | Hatás és döntés |
|---|---|
| Viselkedéscsere – REQ-001-07 | Az Admin többé nem választ User-jelszót. A címzett saját jelszóval fejezi be a meghívást. Ez felülírja a MAIR-001 közvetlen User-létrehozását és az ehhez tartozó tesztlépéseket. |
| Pontosítás – REQ-002 első Admin | Marad a telepítői kód, név, e-mail és kétszeri jelszó; nincs meghívás vagy meglévő fiókok újraaktiválása. |
| Új – REQ-001-08, REQ-010 | Közös lábléc és egy tartós, csak Admin által állítható időkorlát. Első fejlesztői jelzés: 0.1.0-dev. |
| Külön folyamat – REQ-002-06 | A generált jelszó helyett visszaállító link szerepel a PR-ban. Nem része ennek a feladatnak; meglévő fiók jelszava meghívással nem írható át. |
| Későbbi modulok | REQ-001-06 összesítés, -09 fájlonkénti atomosság és hibajelzés; számlakulcs és felülírás profilonként, fájltörlés, adószámfigyelmeztetés, tételcsere és értékmegőrzés; földhasználati átfedés, bevallások és partnerek profilhatárai. Külön adatmodell- és jogosultsági tesztek kellenek majd, most nincs ilyen módosítás. |

## Értelmezés és sikerfeltétel

- A REQ-002-03 csak belépőoldalt enged Vendégnek. A PR-ban pontosítandó kivétel: telepítés után kizárólag érvényes meghívó birtokában érhető el az első jelszó űrlapja; ez nem nyilvános regisztráció. A REQ-010 „jelszómódosító” ideje itt csak a meghívásra vonatkozik.
- A verzió harmadik tagjának „módosítás” egysége nincs pontosítva. Most az előírt kezdőérték rögzített; későbbi számozás, rc és átvétel nem automatikus.
- A helyi próba akkor sikeres, ha egy meghívásból legfeljebb egy User lehet, a címzett beléphet, és a profilok elkülönülnek. Django saját aláírása, jelszókezelése és helyi levélbefogója elegendő; nincs új szolgáltató vagy valódi kézbesítés. Utóbbi éles bevezetés előtt külön döntés és ellenőrzés.
- A fenti szűkítés mellett nincs blokkoló döntés. Ez terv, nem megvalósítási vagy kiadási jóváhagyás.
