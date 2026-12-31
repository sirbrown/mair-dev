"""NAV XLSX ellenőrzése és atomi betöltése; a beolvasó nem ad ki forrásadatot hibában."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import PurePosixPath
import re
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

from defusedxml.ElementTree import iterparse
from defusedxml.common import DefusedXmlException
from django.db import transaction
from openpyxl import DEFUSEDXML, LXML
from openpyxl.reader.excel import ExcelReader
from openpyxl.utils.cell import coordinate_to_tuple
from openpyxl.utils.datetime import from_excel
from openpyxl.worksheet._reader import VALUE_TAG, WorkSheetParser

from .forms import PartnerForm
from .invoice_schema import HEADER, HEADER_SHEET, ITEM, ITEM_SHEET, OPTIONAL_TITLE, PARTNER
from .models import Invoice, InvoiceArchive, InvoiceItem, Partner

MIB = 1024 * 1024
MAX_FILES, MAX_FILE, MAX_TOTAL = 10, 10 * MIB, 20 * MIB
MAX_MEMBERS, MAX_EXPANDED, MAX_ROWS = 500, 50 * MIB, 50_000
MAX_XML_DEPTH, XLSX_COLUMNS = 128, 16_384
DEFAULT_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"

PACKAGE_ERROR = "Nem olvasható vagy nem támogatott XLSX-csomag."
BLOCKED = "Képlet, makró, külső vagy aktív hivatkozás nem engedélyezett."



# Csak közvetlen, belső A1-hivatkozás vagy ezek egyesítése engedélyezett
# (például az Excel nyomtatási tartománya és címsorai).
NAME_SHEET = r"(?:'(?:[^'\[\]]|'')+'|[\w.]+)!"
NAME_COL = r"\$?[A-Za-z]{1,3}"
NAME_ROW = r"\$?[1-9][0-9]{0,6}"
NAME_CELL = NAME_COL + NAME_ROW
NAME_REFERENCE = re.compile(
    rf"(?:{NAME_SHEET})?(?:{NAME_CELL}(?::{NAME_CELL})?|{NAME_COL}:{NAME_COL}|{NAME_ROW}:{NAME_ROW})"
)


def is_range_name(value):
    # A vessző idézőjeles lapnévben is előfordulhat; teljes hivatkozásokat olvasunk.
    value = (value or "").strip().removeprefix("=")
    offset = 0
    while match := NAME_REFERENCE.match(value, offset):
        end = match.end()
        if end == len(value):
            return True
        if value[end] != ",":
            break
        offset = end + 1
    return False


@dataclass(frozen=True)
class Location:
    reason: str
    sheet: str = "–"
    row: int | str = "–"
    field: str = "–"


class ImportIssue(Exception):
    def __init__(self, reason, sheet="–", row="–", field="–"):
        self.location = Location(reason, sheet, row, field)
        super().__init__(reason)


def check_package(data):
    """Ellenőrzés kibontás/lemezre írás nélkül, független tényleges bájthatárral."""
    if len(data) > MAX_FILE:
        raise ImportIssue("A fájl meghaladja a 10 MiB-os korlátot.")
    try:
        with ZipFile(BytesIO(data)) as archive:
            members = archive.infolist()
            if (len(members) > MAX_MEMBERS or sum(m.file_size for m in members) > MAX_EXPANDED):
                raise ImportIssue("Az XLSX túllépi a ZIP tag- vagy méretkorlátját.")
            names = {m.filename for m in members}
            if len(names) != len(members) or not {"[Content_Types].xml", "_rels/.rels"} <= names:
                raise ImportIssue(PACKAGE_ERROR)
            remaining = MAX_EXPANDED
            workbook_xml = False
            for member in members:
                name = member.filename
                low = name.lower()
                if (member.flag_bits & 1 or name.startswith("/") or "\\" in name
                        or ".." in PurePosixPath(name).parts):
                    raise ImportIssue(PACKAGE_ERROR)
                if any(fragment in low for fragment in
                       ("vbaproject", "macrosheet", "externallink", "activex", "/embeddings/", "/connections.")):
                    raise ImportIssue(BLOCKED)
                with archive.open(member) as source:
                    class Bounded:
                        def read(self, size):
                            nonlocal remaining
                            chunk = source.read(min(size, remaining + 1))
                            remaining -= len(chunk)
                            if remaining < 0:
                                raise ImportIssue("Az XLSX túllépi a kibontási méretkorlátot.")
                            return chunk

                    reader = Bounded()
                    if low.endswith((".xml", ".rels")):
                        # A szülőből is leválasztjuk a beolvasott elemet (nem halmozódnak a sorok).
                        stack = []
                        cells_in_row = 0
                        for event, elem in iterparse(reader, events=("start", "end"),
                                                     forbid_dtd=True, forbid_entities=True, forbid_external=True):
                            tag = elem.tag.rsplit("}", 1)[-1]
                            if event == "start":
                                stack.append(elem)
                                if len(stack) > MAX_XML_DEPTH:
                                    raise ImportIssue(PACKAGE_ERROR)
                                if tag == "row":
                                    cells_in_row = 0
                                elif tag == "c" and len(stack) > 1 and stack[-2].tag.endswith("}row"):
                                    cells_in_row += 1
                                    if cells_in_row > XLSX_COLUMNS:
                                        raise ImportIssue(PACKAGE_ERROR)
                                continue
                            kind = (elem.get("ContentType") or "").lower()
                            relation = (elem.get("Type") or "").lower()
                            if name == "[Content_Types].xml" and kind == DEFAULT_XLSX:
                                part = elem.get("PartName", "").lstrip("/")
                                workbook_xml = part in names and part.lower().endswith(".xml")
                            if relation.rsplit("/", 1)[-1] in {
                                "officedocument", "worksheet", "chartsheet", "sharedstrings", "styles"
                            } and not (elem.get("Target") or "").lower().endswith(".xml"):
                                raise ImportIssue(PACKAGE_ERROR)
                            if (tag in {"f", "formula", "formula1", "formula2", "externalReference",
                                        "oleObject", "ddeLink"}
                                    or (elem.get("TargetMode") or "").lower() == "external"
                                    or any(x in (kind + relation) for x in
                                           ("macroenabled", "vbaproject", "externallink", "macrosheet",
                                            "activex", "connections", "oleobject"))
                                    or (tag == "definedName" and not is_range_name(elem.text))):
                                raise ImportIssue(BLOCKED)
                            stack.pop()
                            if stack:
                                stack[-1].remove(elem)
                            elem.clear()
                    else:
                        while reader.read(65536):
                            pass
            if not workbook_xml:
                raise ImportIssue(PACKAGE_ERROR)
    except (BadZipFile, ZlibError, OSError, RuntimeError, EOFError, ParseError,
            DefusedXmlException, NotImplementedError, ValueError, UnicodeError) as exc:
        raise ImportIssue(PACKAGE_ERROR) from exc


class NAVReader(ExcelReader):
    # Nem üzleti metaadat; névvel együtt megjelenő olvasófigyelmeztetést sem kérünk.
    def read_custom(self):
        pass


def open_workbook(data):
    if not DEFUSEDXML or LXML:
        raise RuntimeError("Nem a védett XLSX-olvasó van beállítva.")
    reader = NAVReader(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    try:
        reader.read()
        return reader.wb
    except BaseException:
        reader.archive.close()
        raise


def validate_package(data):
    check_package(data)
    try:
        open_workbook(data).close()
    except (BadZipFile, OSError, ValueError, TypeError, KeyError, IndexError, AttributeError,
            OverflowError, InvalidOperation, ParseError, DefusedXmlException) as exc:
        raise ImportIssue(PACKAGE_ERROR) from exc


class ExactRows(WorkSheetParser):
    """Openpyxl olvasó; a numerikus XML-érték nem megy át bináris lebegőponton."""

    def parse_cell(self, element):
        kind = element.get("t", "n")
        raw = element.findtext(VALUE_TAG)
        style = int(element.get("s", 0))
        if kind == "n" and raw is not None:
            coord = element.get("r")
            self.col_counter = coordinate_to_tuple(coord)[1] if coord else self.col_counter + 1
            if style in self.date_formats:
                try:
                    number = decimal_value(raw)
                    if not -730000 <= number <= 3650000 or number != number.to_integral_value() or style in self.timedelta_formats:
                        raise ValueError
                    raw = from_excel(int(number), self.epoch)
                except (ValueError, OverflowError, InvalidOperation):
                    kind, raw = "e", raw
            return {"row": self.row_counter, "column": self.col_counter,
                    "value": raw, "data_type": kind, "style_id": style}
        cell = super().parse_cell(element)
        if kind in {"e", "f"}:
            cell["data_type"] = kind
        return cell


DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[eE][+-]?[0-9]+)?\Z")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
PATTERNS = {"taxpayer": r"[0-9]{8}", "vat": r"[0-9]", "county": r"[0-9]{2}",
            "country": r"[A-Za-z]{2}", "currency": r"[A-Za-z]{3}"}
NUMBERS = {"decimal", "integer", "positive"}


def decimal_value(text):
    if not DECIMAL.fullmatch(text):
        raise ValueError
    return Decimal(text.replace(",", "."))


def canonical(number):
    """Azonos érték → azonos szöveg, kontextusfüggő Decimal.normalize nélkül."""
    if not number:
        return "0"
    sign, digits, exponent = number.as_tuple()
    end = len(digits)
    while end > 1 and not digits[end - 1]:
        end -= 1
    return str(Decimal((sign, digits[:end], exponent + len(digits) - end)))


def convert(value, column):
    if isinstance(value, str):
        value = value.strip()
    if value is None or value == "" or (isinstance(value, str) and value.lower() == "n/a"):
        if column.required:
            raise ValueError("Kötelező érték hiányzik.")
        return None
    kind = column.kind
    if kind == "flag":
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.casefold() in {"igen", "nem"}:
            return value.casefold() == "igen"
        raise ValueError("Igen vagy Nem jelölés szükséges.")
    if kind == "date":
        if isinstance(value, datetime) and value.time() == datetime.min.time() and value.tzinfo is None:
            return value.date()
        if type(value) is date:
            return value
        if isinstance(value, str) and DATE.fullmatch(value):
            try:
                return date.fromisoformat(value)
            except ValueError:
                pass
        raise ValueError("Érvényes, idő nélküli dátum szükséges (ÉÉÉÉ-HH-NN).")
    if kind in NUMBERS:
        try:
            number = decimal_value(str(value))
            if kind != "decimal" and number != number.to_integral_value():
                raise ValueError
            if kind == "positive" and number <= 0:
                raise ValueError
            return canonical(number)
        except (ValueError, InvalidOperation):
            raise ValueError({"decimal": "Pontos decimális szám szükséges.",
                              "integer": "Egész szám szükséges.",
                              "positive": "Pozitív egész szám szükséges."}[kind]) from None
    value = str(value)
    if kind in PATTERNS and not re.fullmatch(PATTERNS[kind], value):
        raise ValueError("Az érték formátuma érvénytelen.")
    return value


def read_sheet(sheet, columns, workbook):
    labels = {column.label: column for column in columns}
    allowed = set(labels) | ({OPTIONAL_TITLE} if sheet.title == HEADER_SHEET else set())
    positions = {}
    found = False
    last_row = 0
    with sheet._get_source() as source:
        parser = ExactRows(source, sheet._shared_strings, epoch=workbook.epoch,
                           date_formats=workbook._date_formats, timedelta_formats=workbook._timedelta_formats)
        for row, cells in parser.parse():
            if row > MAX_ROWS + 1:
                raise ImportIssue("A munkalap meghaladja az 50 000 adatsort.", sheet.title, row)
            if row <= last_row:
                raise ImportIssue("Ismétlődő vagy fordított munkalapsor.", sheet.title, row)
            last_row = row
            if row == 1:
                seen = set()
                for cell in cells:
                    value = cell["value"]
                    if value is None or isinstance(value, str) and not value.strip():
                        continue
                    title = value.strip() if isinstance(value, str) else None
                    if title not in allowed:
                        raise ImportIssue("Ismeretlen oszlopcím.", sheet.title, row,
                                          f'{cell["column"]}. oszlop')
                    if title in seen or cell["column"] in positions:
                        raise ImportIssue("Ismételt oszlopcím vagy oszlophely.", sheet.title, row, title)
                    seen.add(title)
                    positions[cell["column"]] = labels.get(title)
                for column in columns:
                    if column.label not in seen:
                        raise ImportIssue("Hiányzó oszlop.", sheet.title, row, column.label)
                continue
            if not positions:
                raise ImportIssue("Az első sorban oszlopcímek szükségesek.", sheet.title, 1)
            if not any(c["value"] is not None and str(c["value"]).strip() for c in cells):
                continue
            values = dict.fromkeys(column.key for column in columns)
            seen_cols = set()
            for cell in cells:
                index = cell["column"]
                if not 1 <= index <= XLSX_COLUMNS:
                    raise ImportIssue("Érvénytelen oszlophely.", sheet.title, row)
                if index in seen_cols:
                    raise ImportIssue("Ismételt oszlophely.", sheet.title, row, f"{index}. oszlop")
                seen_cols.add(index)
                column = positions.get(index)
                if index not in positions and cell["value"] is not None:
                    raise ImportIssue("Érték oszlopcím nélküli helyen.", sheet.title, row, f"{index}. oszlop")
                if column is not None:
                    try:
                        if cell["data_type"] in {"f", "e"}:
                            raise ValueError("Hibás, időt tartalmazó vagy képletes cella.")
                        values[column.key] = convert(cell["value"], column)
                    except ValueError as exc:
                        raise ImportIssue(str(exc), sheet.title, row, column.label) from None
            for column in columns:
                if column.required and values[column.key] is None:
                    raise ImportIssue("Kötelező érték hiányzik.", sheet.title, row, column.label)
            found = True
            yield row, values
    if not found:
        raise ImportIssue("Üres munkalap vagy nincs adatsor.", sheet.title, 1)


def business_key(values):
    return values["invoice_number"], values["seller_taxpayer"]


def read_import(data, profile):
    check_package(data)
    try:
        workbook = open_workbook(data)
        try:
            worksheets = {sheet.title: sheet for sheet in workbook.worksheets}
            if set(worksheets) != {HEADER_SHEET, ITEM_SHEET} or len(workbook.sheetnames) != 2:
                raise ImportIssue("Pontosan a két NAV-munkalap szükséges.")
            headers, items, warnings = {}, {}, []
            expected_buyer = (profile.taxpayer_id, profile.vat_code, profile.county_code)
            for row, values in read_sheet(worksheets[HEADER_SHEET], HEADER, workbook):
                key = business_key(values)
                if key in headers:
                    raise ImportIssue("Ismételt számlakulcs.", HEADER_SHEET, row, HEADER[0].label)
                headers[key] = (row, values)
                items[key] = {}
                buyer = tuple(values["buyer_" + part] for part in ("taxpayer", "vat", "county"))
                if not all(buyer) or buyer != expected_buyer:
                    warnings.append(Location("A vevő adószáma hiányzik vagy eltér a profilétól.",
                                             HEADER_SHEET, row, "Vevő adószáma"))
            for row, item in read_sheet(worksheets[ITEM_SHEET], ITEM, workbook):
                key = business_key(item)
                if key not in headers:
                    raise ImportIssue("A tételhez nincs fejléc.", ITEM_SHEET, row, ITEM[0].label)
                number = item["line_number"]
                if number in items[key]:
                    raise ImportIssue("Ismételt tételsorszám.", ITEM_SHEET, row, ITEM[5].label)
                items[key][number] = item
                if not item["buyer_taxpayer"] or item["buyer_taxpayer"] != profile.taxpayer_id:
                    warnings.append(Location("A vevő törzsszáma hiányzik vagy eltér a profilétól.",
                                             ITEM_SHEET, row, ITEM[1].label))
            for key, (row, _) in headers.items():
                if not items[key]:
                    raise ImportIssue("A számlához nincs tétel.", HEADER_SHEET, row, HEADER[0].label)
            return headers, items, warnings
        finally:
            workbook.close()
    except (BadZipFile, OSError, ValueError, TypeError, KeyError, IndexError, AttributeError,
            OverflowError, InvalidOperation, ParseError, DefusedXmlException) as exc:
        raise ImportIssue(PACKAGE_ERROR) from exc


def check_partner_rows(profile, headers):
    for row, header in headers.values():
        form = PartnerForm({column.key: header[column.key] for column in PARTNER})
        if form.is_valid():
            continue
        # A kézzel védett partnerhez nem írunk a forrásból.
        if Partner.objects.filter(profile=profile, seller_taxpayer=header["seller_taxpayer"], manual=True).exists():
            continue
        for column in PARTNER:
            if errors := form.errors.get(column.key):
                raise ImportIssue(str(errors[0]), HEADER_SHEET, row, column.label)


@transaction.atomic
def save_import(profile, archive_id, headers, items):
    # Az egyetlen fájl teljes módosítása ugyanabban a tranzakcióban; SQLite-on
    # a párhuzamos író vagy sorban sikerül, vagy hiba után újrapróbálható.
    InvoiceArchive.objects.filter(profile=profile).only("pk").select_for_update().get(pk=archive_id)
    check_partner_rows(profile, headers)
    for key, (_, header) in headers.items():
        invoice, _ = Invoice.objects.update_or_create(
            profile=profile, invoice_number=key[0], seller_taxpayer=key[1],
            defaults={**header, "isDeleted": False})
        invoice.items.all().delete()
        InvoiceItem.objects.bulk_create(
            (InvoiceItem(invoice=invoice, **item) for item in items[key].values()), batch_size=500)
        partner, created = Partner.objects.get_or_create(
            profile=profile, seller_taxpayer=key[1],
            defaults={column.key: header[column.key] for column in PARTNER})
        if not created:
            Partner.objects.filter(pk=partner.pk, manual=False).update(
                **{column.key: header[column.key] for column in PARTNER})
