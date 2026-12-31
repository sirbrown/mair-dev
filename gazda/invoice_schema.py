"""A NAV oszlopcímek és a MAIR mezők közös, sorrendfüggetlen szerződése."""
from typing import NamedTuple


class Column(NamedTuple):
    key: str
    label: str
    kind: str
    required: bool = False


HEADER_SHEET = "Fejléc adatok"
ITEM_SHEET = "Tétel adatok"
OPTIONAL_TITLE = "Az adatszolgáltatás maga a számla"

HEADER = (
    Column("invoice_number", "Számla sorszáma", "text", True),
    Column("issued", "Számla kelte", "date", True),
    Column("performed", "Teljesítés dátuma", "date"),
    Column("currency", "Számla pénzneme", "currency"),
    Column("exchange_rate", "Alkalmazott árfolyam", "decimal"),
    Column("seller_taxpayer", "Eladó adószáma (törzsszám)", "taxpayer", True),
    Column("seller_vat", "Eladó adószáma (ÁFA-kód)", "vat"),
    Column("seller_county", "Eladó adószáma (megyekód)", "county"),
    Column("seller_name", "Eladó neve", "text", True),
    Column("seller_country", "Eladó országkódja", "country"),
    Column("seller_postal", "Eladó irányítószáma", "text"),
    Column("seller_city", "Eladó települése", "text"),
    Column("seller_address", "Eladó többi címadata", "text"),
    Column("buyer_taxpayer", "Vevő adószáma (törzsszám)", "taxpayer"),
    Column("buyer_vat", "Vevő adószáma (ÁFA-kód)", "vat"),
    Column("buyer_county", "Vevő adószáma (megyekód)", "county"),
    Column("buyer_name", "Vevő neve", "text"),
    Column("buyer_status", "Vevő státusza", "text"),
    Column("buyer_eu_tax", "Vevő közösségi adószáma", "text"),
    Column("buyer_foreign_tax", "Vevő harmadik országbeli adószáma", "text"),
    Column("buyer_country", "Vevő országkódja", "country"),
    Column("buyer_postal", "Vevő irányítószáma", "text"),
    Column("buyer_city", "Vevő települése", "text"),
    Column("buyer_address", "Vevő többi címadata", "text"),
    Column("original_number", "Eredeti számla száma", "text"),
    Column("modification_date", "Módosító okirat kelte", "date"),
    Column("modification_index", "Módosítás sorszáma", "integer"),
    Column("net_currency", "Számla nettó összege (a számla pénznemében)", "decimal"),
    Column("net_huf", "Számla nettó összege (forintban)", "decimal"),
    Column("vat_currency", "Számla ÁFA összege (a számla pénznemében)", "decimal"),
    Column("vat_huf", "Számla ÁFA összege (forintban)", "decimal"),
    Column("gross_currency", "Számla bruttó összege (a számla pénznemében)", "decimal"),
    Column("gross_huf", "Számla bruttó összege (forintban)", "decimal"),
    Column("payment_due", "Fizetési határidő", "date"),
    Column("payment_method", "Fizetési mód", "text"),
    Column("small_taxpayer", "Kisadózó jelölése", "flag"),
    Column("cash_accounting", "Pénzforgalmi elszámolás jelölése", "flag"),
    Column("invoice_type", "Számla típusa", "text"),
)

ITEM = (
    Column("invoice_number", "Számla sorszáma", "text", True),
    Column("buyer_taxpayer", "Vevő adószáma (törzsszám)", "taxpayer"),
    Column("buyer_name", "Vevő neve", "text"),
    Column("seller_taxpayer", "Eladó adószáma (törzsszám)", "taxpayer", True),
    Column("seller_name", "Eladó neve", "text"),
    Column("line_number", "Tétel sorszáma", "positive", True),
    Column("original_line", "Módosítással érintett tétel sorszáma", "integer"),
    Column("modification_type", "Módosítás jellege", "text"),
    Column("description", "Megnevezés", "text"),
    Column("quantity", "Mennyiség", "decimal"),
    Column("unit", "Mennyiségi egység", "text"),
    Column("unit_price", "Egységár", "decimal"),
    Column("net_currency", "Nettó összeg (a számla pénznemében)", "decimal"),
    Column("net_huf", "Nettó összeg (forintban)", "decimal"),
    Column("vat_rate", "Adó mértéke", "decimal"),
    Column("exempt", "Áfamentesség jelölés", "flag"),
    Column("exemption_case", "Áfamentesség esete", "text"),
    Column("exemption_description", "Áfamentesség leírása", "text"),
    Column("outside_scope", "ÁFA törvény hatályán kívüli jelölés", "flag"),
    Column("outside_case", "ÁFA törvény hatályon kívüliségének esete", "text"),
    Column("outside_description", "ÁFA törvény hatályon kívüliségének leírása", "text"),
    Column("special_tax_case", "Adóalap és felszámított adó eltérésének esete", "text"),
    Column("special_tax_rate", "Eltérő adóalap és felszámított adó adómérték, adótartalom", "decimal"),
    Column("reverse_charge", "Belföldi fordított adózás jelölés", "flag"),
    Column("margin_with_tax", "Áthárított adót tartalmazó különbözet szerinti adózás", "flag"),
    Column("margin_without_tax", "Áthárított adót nem tartalmazó különbözet szerinti adózás", "flag"),
    Column("margin_tax", "Különbözet szerinti adózás", "flag"),
    Column("vat_currency", "ÁFA összeg (a számla pénznemében)", "decimal"),
    Column("vat_huf", "ÁFA összeg (forintban)", "decimal"),
    Column("gross_currency", "Bruttó összeg (a számla pénznemében)", "decimal"),
    Column("gross_huf", "Bruttó összeg (forintban)", "decimal"),
    Column("vat_content", "ÁFA tartalom", "decimal"),
    Column("advance", "Előleg jelleg jelölése", "flag"),
    Column("exchange_rate", "Tétel árfolyam", "decimal"),
    Column("performed", "Tétel teljesítés dátuma", "date"),
    Column("no_vat_section17", "Nincs felszámított áfa az áfa törvény 17. § alapján", "flag"),
)

PARTNER = tuple(column for column in HEADER if column.key.startswith("seller_"))
