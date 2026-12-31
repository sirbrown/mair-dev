# MAIR-005 – K-01: tételszintű vevőellenőrzés

**Ready v1.1** · Alap: [MAIR-005](MAIR-005.md) (`5127cb5`) · [K-01](MAIR-005-review-report.md) (`22c0a9b`) · REQ-003-06 (`3c08e985`, `docs/product/requirements.md`).

Kizárólag az AC3 pontosítása. Az eredeti feladat minden elfogadási feltétele változatlanul érvényes.

**Döntés:** A fejléc három adószámrészének ellenőrzésétől függetlenül a `gazda/invoice_import.py` minden tételsor normalizált `buyer_taxpayer` értékét közvetlenül a saját `FarmerProfile.taxpayer_id` mezőjével hasonlítsa össze. A tétellapon csak a törzsszám szerepel; áfakódot és megyekódot itt ne kérjen számon.

Hiány vagy eltérés esetén a fájl eredményében magyar figyelmeztetés azonosítsa az érintett tételsort. Ez önmagában nem akadályozhatja az importot. A forrás szerinti tételérték maradjon meg, hiánynál NULL; a formátumhibák kezelése nem változik.

**Ellenőrzés kizárólag mesterséges XLSX-szel:**
- Automatizált: egyező fejléc mellett egyező, eltérő és hiányzó vevői törzsszámú tételek közül csak az utóbbi kettőre érkezik figyelmeztetés. Más hiba nélkül mindhárom mentődik, értékeik visszaolvashatók. Eltérő fejléc és profilhoz illeszkedő tétel esetén csak a fejléc miatt jár vevőfigyelmeztetés.
- Böngésző: egyező fejléc és eltérő tétel esetén együtt látható a sikeres import és a tételsor figyelmeztetése.
