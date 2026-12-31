"""Kizárólag mesterséges, memóriában előállított NAV-szerkezetű munkafüzetek."""
from datetime import date
from io import BytesIO

from openpyxl import Workbook

from gazda.invoice_schema import HEADER, HEADER_SHEET, ITEM, ITEM_SHEET, OPTIONAL_TITLE

PROFILE = dict(family_name="Minta", given_name="Gazda", taxpayer_id="00110011", vat_code="1",
               county_code="02", country_code="HU", postal_code="1111", city="Mintatelep",
               address="Példa út 1.", tax_id="0123456789")
SENTINEL = "SZINTETIKUS-jelző-Külsőnek-tilos"

HEADER_VALUES = (
    " PróbA-0001 ", date(2026, 1, 2), "2026-01-03", "EUR", "401,12345678901234567890123456789012345",
    "00012345", "2", "07", SENTINEL, "HU", "0123", "Mintaváros", "Minta utca 5.",
    "00220022", "4", "03", "Minta vevő", "Belföldi", "EU000001", "EXT000002", "DE",
    "A-12", "Példatelep", "Minta út 8.", "Eredeti-0", "2026-01-04", "003", "-1.234567890123456789e5",
    "-123,45", "-21.125", "-2134", "-5.012", "-987.654", "2026-01-11", "Átutalás",
    "Nem", True, "Módosító",
)
ITEM_VALUES = (
    "PróbA-0001", "00330033", "Eltérő tételvevő", "00012345", "Eltérő tételeladó", "1",
    "7", "Módosítás", "Kizárólag szintetikus termék", "-0,0000001", "kg", "123456789.123456789",
    "0", "-32", "0.27", False, "Minta eset", "Minta leírás", "Igen", "Más eset",
    "Más leírás", "Eltérés próbája", "0.123456789123456789", True, "Nem", "Igen",
    False, "-12.3", "-15.4", "-2.73", "-355", "0.2125984", "Nem", "400.55",
    date(2026, 2, 1), True,
)


def header(**changes):
    return dict(zip((c.key for c in HEADER), HEADER_VALUES, strict=True)) | changes


def item(**changes):
    return dict(zip((c.key for c in ITEM), ITEM_VALUES, strict=True)) | changes


def xlsx(headers=None, items=None, *, shuffled=False, optional=True, edit=None):
    book = Workbook(write_only=edit is None)
    if edit:
        book.remove(book.active)
    for name, columns, rows in ((HEADER_SHEET, HEADER, headers if headers is not None else [header()]),
                                (ITEM_SHEET, ITEM, items if items is not None else [item()])):
        sheet = book.create_sheet(name)
        columns = list(reversed(columns)) if shuffled else list(columns)
        titles = [f" {c.label} " if shuffled else c.label for c in columns]
        opt = optional and name == HEADER_SHEET
        sheet.append(titles + ([OPTIONAL_TITLE] if opt else []))
        for row in rows:
            sheet.append([row.get(c.key) for c in columns] + (["Nem"] if opt else []))
    if edit:
        edit(book)
    with BytesIO() as output:
        book.save(output)
        return output.getvalue()


def series(size, *, seller="00012345"):
    return ([header(invoice_number=f"Minta-{i:06}", seller_taxpayer=seller,
                    buyer_taxpayer=PROFILE["taxpayer_id"], buyer_vat=PROFILE["vat_code"],
                    buyer_county=PROFILE["county_code"]) for i in range(size)],
            [item(invoice_number=f"Minta-{i:06}", seller_taxpayer=seller) for i in range(size)])
