from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, close_old_connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from openpyxl.workbook.defined_name import DefinedName

from gazda.account_views import confirmation
from gazda.invoice_import import (MAX_EXPANDED, MAX_FILE, MAX_MEMBERS, MAX_ROWS, NUMBERS, ImportIssue,
                                  check_package, read_import, save_import, validate_package)
from gazda.invoice_schema import HEADER, HEADER_SHEET, ITEM, ITEM_SHEET
from gazda.models import Account, FarmerProfile, Invoice, InvoiceArchive, InvoiceItem, Partner

from .nav_fixtures import PROFILE, SENTINEL, header, item, series, xlsx

PASSWORD = "MintaJelszo005"


def account(label, role="user", *, profile=True):
    user = Account.objects.create_user(email=f"{label}@example.test", name=f"Minta {label}",
                                       password=PASSWORD, role=role)
    return user, FarmerProfile.objects.create(owner=user, **PROFILE) if profile else None


def file(data=None, name="minta.xlsx"):
    return SimpleUploadedFile(name, xlsx() if data is None else data)


def archive(profile, data=None, name="minta.xlsx"):
    data = xlsx() if data is None else data
    return InvoiceArchive.objects.create(profile=profile, filename=name, size=len(data), content=data)


def archive_import(profile, data=None):
    uploaded = archive(profile, data)
    heads, items, _ = read_import(uploaded.content, profile)
    save_import(profile, uploaded.pk, heads, items)
    return uploaded


def business_state():
    return [list(model.objects.order_by("pk").values()) for model in (Invoice, InvoiceItem, Partner)]


def change_package(data, *, replace=None, extra=()):
    with ZipFile(BytesIO(data)) as original, BytesIO() as output:
        with ZipFile(output, "w", ZIP_DEFLATED) as changed:
            for name in original.namelist():
                value = original.read(name)
                changed.writestr(name, replace(name, value) if replace else value)
            for name, value in extra:
                changed.writestr(name, value)
        return output.getvalue()


def keep_size(data, target):
    # Az extra tag alapértelmezett tömörítését a ZIP első írásnál rögzítjük.
    with ZipFile(BytesIO(data)) as original, BytesIO() as output:
        with ZipFile(output, "w") as changed:
            for info in original.infolist():
                changed.writestr(info, original.read(info))
            changed.writestr("minta.dat", b"")
        baseline = output.getvalue()
    with BytesIO(baseline) as output:
        # Egyszer, az üres fájl helyére készítjük el a csomagot.
        with ZipFile(BytesIO(baseline)) as original, ZipFile(output, "w") as changed:
            for info in original.infolist():
                changed.writestr(info, b"0" * (target - len(baseline)) if info.filename == "minta.dat"
                                  else original.read(info))
        return output.getvalue()


class MAIR005(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user, cls.profile = account("sajat")
        cls.admin, cls.other = account("masik", "admin")
        cls.no_profile, _ = account("profil-nelkul", profile=False)

    def setUp(self):
        self.client.force_login(self.user)

    def post(self, url, data=None, **options):
        return self.client.post(reverse(url), data or {}, **options)

    def run_file(self, *files, **options):
        return self.post("invoice_run", {"ids": [file.pk for file in files]}, **options)

    def upload(self, *files, **options):
        return self.post("invoice_upload", {"incoming": "on", "files": files}, **options)

    def test_isolation_for_each_endpoint(self):
        target = archive_import(self.other)
        invoice = Invoice.objects.get(profile=self.other)
        partner = Partner.objects.get(profile=self.other)
        static = {"invoice_archive": "get", "invoice_upload": "post", "invoice_run": "post",
                  "invoice_list": "get", "partner_list": "get", "partner_new": "get"}
        per_object = {"invoice_download": ("get", target), "archive_delete": ("post", target),
                      "invoice_detail": ("get", invoice), "invoice_delete": ("post", invoice),
                      "partner_edit": ("get", partner), "partner_delete": ("post", partner)}
        for client, expected in ((Client(), 302), (Client(), 403)):
            if expected == 403:
                client.force_login(self.no_profile)
            for name, method in static.items():
                with self.subTest(name=name, expected=expected):
                    response = getattr(client, method)(reverse(name))
                    self.assertEqual(response.status_code, expected)
                    if expected == 403:
                        self.assertContains(response, reverse("profile"), status_code=403)
            for name, (method, obj) in per_object.items():
                self.assertEqual(getattr(client, method)(reverse(name, args=[obj.pk])).status_code, expected)
        for name, (method, obj) in per_object.items():
            for ident in (obj.pk, obj.pk + 100):
                response = getattr(self.client, method)(reverse(name, args=[ident]), {"confirm": "on"})
                self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.post(reverse("partner_edit", args=[partner.pk]), {}).status_code, 404)
        own = archive(self.profile)
        before = business_state()
        self.assertEqual(self.run_file(own, target).status_code, 404)
        self.assertEqual(self.run_file(own, type("Missing", (), {"pk": 9999})()).status_code, 404)
        self.assertEqual(business_state(), before)
        for url in ("invoice_archive", "invoice_list", "partner_list"):
            self.assertNotContains(self.client.get(reverse(url)), SENTINEL)
        self.assertEqual(self.run_file(own).status_code, 302)
        self.assertEqual(Invoice.objects.count(), 2)
        self.assertEqual(Partner.objects.count(), 2)
        self.client.force_login(self.admin)
        self.assertEqual(self.run_file(target).status_code, 302)
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        self.client.force_login(self.user)
        self.assertRedirects(self.client.get(reverse("invoice_list")), reverse("login"))

    def test_csrf_and_methods(self):
        target = archive_import(self.profile)
        invoice, partner = Invoice.objects.get(), Partner.objects.get()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        for name, args in (
            ("invoice_upload", []), ("invoice_run", []), ("archive_delete", [target.pk]),
            ("invoice_delete", [invoice.pk]), ("partner_new", []), ("partner_edit", [partner.pk]),
            ("partner_delete", [partner.pk]),
        ):
            url = reverse(name, args=args)
            self.assertEqual(client.post(url).status_code, 403)
            for meth in ("put", "patch", "delete"):
                self.assertEqual(getattr(client, meth)(url).status_code, 405)
            if name not in ("partner_new", "partner_edit"):
                self.assertEqual(client.get(url).status_code, 405)
        for name, args in (("invoice_archive", []), ("invoice_list", []), ("invoice_detail", [invoice.pk]),
                           ("invoice_download", [target.pk]), ("partner_list", [])):
            self.assertEqual(client.post(reverse(name, args=args)).status_code, 405)

    def test_archive_empty_twin_download_and_delete(self):
        path = reverse("invoice_archive")
        self.assertContains(self.client.get(path), "Az archívum üres")
        self.assertContains(self.client.get(reverse("invoice_list")), "Nincs megjeleníthető számla")
        self.assertContains(self.client.get(reverse("partner_list")), "Nincs nyilvántartott partner")
        self.assertContains(self.run_file(), "Nincs kijelölt fájl", status_code=400)
        data, other = xlsx(), xlsx([header(seller_name="Későbbi")])
        self.assertEqual(self.post("invoice_upload", {"files": file(data)}).status_code, 400)
        self.assertEqual(self.upload(file(data), file(other), follow=True).status_code, 200)
        old, new = InvoiceArchive.objects.order_by("pk")
        self.assertEqual((old.filename, new.filename, old.size), ("minta.xlsx", "minta.xlsx", len(data)))
        self.assertLessEqual(old.uploaded_at, new.uploaded_at)
        self.assertContains(self.client.get(path), "Feltöltve (helyi idő)")
        self.assertFalse(Invoice.objects.exists())
        response = self.client.get(reverse("invoice_download", args=[old.pk]))
        self.assertEqual(response.content, data)
        self.assertIn('attachment; filename="minta.xlsx"', response.headers["Content-Disposition"])
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertContains(self.run_file(new, old, follow=True), "Sikeres import")
        self.assertEqual(Invoice.objects.get().seller_name, "Későbbi")
        self.assertEqual(Partner.objects.get().seller_name, "Későbbi")
        url = reverse("archive_delete", args=[old.pk])
        self.assertEqual(self.client.post(url).status_code, 400)
        self.assertEqual(self.client.post(url, {"confirm": "on"}).status_code, 302)
        self.assertFalse(InvoiceArchive.objects.filter(pk=old.pk).exists())
        self.assertEqual(Invoice.objects.count(), 1)

    def test_exact_mapping_and_xlsx_numeric_lexeme(self):
        high = "123456789012345678901234567890.0987654321"

        def raw_number(name, data):
            if name == "xl/worksheets/sheet2.xml":
                self.assertIn(b'<c r="L2" t="n"><v>123456789</v></c>', data)
                return data.replace(b'<c r="L2" t="n"><v>123456789</v></c>',
                                    f'<c r="L2" t="n"><v>{high}</v></c>'.encode())
            return data

        source = change_package(xlsx(items=[item(unit_price=123456789)]), replace=raw_number)
        archive_import(self.profile, source)
        self.assertEqual(InvoiceItem.objects.get().unit_price, high)
        uploaded = archive(self.profile, xlsx(shuffled=True, items=[item(), item(line_number="2",
                                                                               advance="n/a", net_currency=None)]))
        result = self.run_file(uploaded, follow=True)
        self.assertContains(result, "A vevő adószáma hiányzik vagy eltér")
        self.assertContains(result, "1 fejléc, 2 tétel")
        invoice = Invoice.objects.get()
        expected_header = (
            "PróbA-0001", date(2026, 1, 2), date(2026, 1, 3), "EUR", "401.12345678901234567890123456789012345",
            "00012345", "2", "07", SENTINEL, "HU", "0123", "Mintaváros", "Minta utca 5.", "00220022",
            "4", "03", "Minta vevő", "Belföldi", "EU000001", "EXT000002", "DE", "A-12", "Példatelep",
            "Minta út 8.", "Eredeti-0", date(2026, 1, 4), "3", "-123456.7890123456789", "-123.45",
            "-21.125", "-2134", "-5.012", "-987.654", date(2026, 1, 11), "Átutalás", False, True, "Módosító",
        )
        expected_item = (
            "PróbA-0001", "00330033", "Eltérő tételvevő", "00012345", "Eltérő tételeladó", "1",
            "7", "Módosítás", "Kizárólag szintetikus termék", "-1E-7", "kg", "123456789.123456789",
            "0", "-32", "0.27", False, "Minta eset", "Minta leírás", True, "Más eset", "Más leírás",
            "Eltérés próbája", "0.123456789123456789", True, False, True, False, "-12.3", "-15.4",
            "-2.73", "-355", "0.2125984", False, "400.55", date(2026, 2, 1), True,
        )
        first, second = invoice.items.order_by("line_number")
        for model, columns, expected in ((invoice, HEADER, expected_header), (first, ITEM, expected_item)):
            for column, value in zip(columns, expected, strict=True):
                with self.subTest(column=column.key):
                    self.assertEqual(getattr(model, column.key), value)
        self.assertIsNone(second.advance)
        self.assertIsNone(second.net_currency)
        detail = self.client.get(reverse("invoice_detail", args=[invoice.pk]))
        for fragment in ("<td>0", "<td>Nem", "<td>–", "2026-02-01"):
            self.assertContains(detail, fragment)

    def test_buyer_warnings_independent_at_item_and_header_level(self):
        matching = dict(buyer_taxpayer=PROFILE["taxpayer_id"], buyer_vat=PROFILE["vat_code"],
                        buyer_county=PROFILE["county_code"])
        source = xlsx([header(**matching)], [
            item(buyer_taxpayer=f" {PROFILE['taxpayer_id']} "),
            item(line_number="2", buyer_taxpayer="00220022"),
            item(line_number="3", buyer_taxpayer=None),
        ])
        result = self.run_file(archive(self.profile, source), follow=True)
        self.assertContains(result, "Sikeres import: 1 fejléc, 3 tétel.")
        self.assertContains(result, "Figyelmeztetések (2)")
        for row in (3, 4):
            self.assertContains(result, f"Munkalap: {ITEM_SHEET} · Sor: {row} · Mező: {ITEM[1].label}")
        self.assertNotContains(result, "A vevő adószáma hiányzik")
        self.assertEqual(list(InvoiceItem.objects.order_by("line_number").values_list("buyer_taxpayer", flat=True)),
                         [PROFILE["taxpayer_id"], "00220022", None])

        source = xlsx(items=[item(buyer_taxpayer=PROFILE["taxpayer_id"])])
        result = self.run_file(archive(self.profile, source), follow=True)
        self.assertContains(result, "Sikeres import: 1 fejléc, 1 tétel.")
        self.assertContains(result, "Figyelmeztetések (1)")
        self.assertContains(result, f"Munkalap: {HEADER_SHEET} · Sor: 2 · Mező: Vevő adószáma")
        self.assertNotContains(result, "A vevő törzsszáma hiányzik")

        before = business_state()
        bad = xlsx([header(**matching)], [item(buyer_taxpayer="nem törzsszám")])
        result = self.run_file(archive(self.profile, bad), follow=True)
        self.assertContains(result, f"Munkalap: {ITEM_SHEET} · Sor: 2 · Mező: {ITEM[1].label}", status_code=400)
        self.assertNotContains(result, "Sikeres import", status_code=400)
        self.assertEqual(business_state(), before)

    def test_partner_validation_precedes_all_business_writes(self):
        archive_import(self.profile)
        before = business_state()
        for seller in ("00056789", "00012345"):
            for field, value in (("seller_country", "hu"), ("seller_postal", "1"),
                                 ("seller_vat", "6"), ("seller_name", "n" * 256)):
                with self.subTest(seller=seller, field=field):
                    source = xlsx([
                        header(invoice_number="Új jó számla", seller_taxpayer="00045678"),
                        header(seller_taxpayer=seller, **{field: value}),
                    ], [item(invoice_number="Új jó számla", seller_taxpayer="00045678"),
                        item(seller_taxpayer=seller)])
                    count = InvoiceArchive.objects.count()
                    self.assertEqual(self.upload(file(source)).status_code, 302)
                    self.assertEqual(InvoiceArchive.objects.count(), count + 1)
                    uploaded = InvoiceArchive.objects.latest("pk")
                    result = self.run_file(uploaded, follow=True)
                    label = next(col.label for col in HEADER if col.key == field)
                    self.assertContains(result, f"Munkalap: {HEADER_SHEET} · Sor: 3 · Mező: {label}", status_code=400)
                    self.assertNotContains(result, "Sikeres import", status_code=400)
                    self.assertEqual(business_state(), before)
                    uploaded.refresh_from_db()
                    self.assertEqual(uploaded.content, source)

        source = xlsx([header(seller_name="Gépi frissítés", seller_postal="AB-12", seller_country=None)])
        uploaded = archive_import(self.profile, source)
        partner = Partner.objects.get()
        self.assertEqual(partner.seller_name, "Gépi frissítés")
        self.assertIsNone(partner.seller_country)
        path = reverse("partner_edit", args=[partner.pk])
        edit = self.client.get(path)
        unchanged = {
            bound.name: bound.value() or "" for bound in edit.context["form"]
        }
        self.assertEqual(self.client.post(path, unchanged).status_code, 302)
        partner.refresh_from_db()
        self.assertTrue(partner.manual)
        self.assertEqual(partner.seller_postal, "AB-12")
        self.assertEqual(Invoice.objects.get().seller_postal, "AB-12")
        self.assertEqual(uploaded.content, source)

        # A védett partnerhez nem írunk: a számlán a forrásérték megmarad.
        archive_import(self.profile, xlsx([header(seller_country="hu", seller_postal="1")]))
        partner.refresh_from_db()
        invoice = Invoice.objects.get()
        self.assertEqual((invoice.seller_country, invoice.seller_postal), ("hu", "1"))
        self.assertEqual((partner.seller_country, partner.seller_postal), (None, "AB-12"))

    def test_defined_names_are_only_direct_internal_ranges(self):
        def workbook(definition, local=False):
            def edit(book):
                target = book[HEADER_SHEET] if local else book
                target.defined_names.add(DefinedName("Proba", attr_text=definition))
            return xlsx(edit=edit)

        archive_import(self.profile)
        before = business_state()
        for definition, local in (("SUM(1,2)", False), ("1+2", True), ("$A$1+$B$2", False),
                                  ("'[külső.xlsx]Minta'!$A$1", True)):
            with self.subTest(definition=definition, local=local):
                source = workbook(definition, local)
                count = InvoiceArchive.objects.count()
                denied = self.upload(file(source))
                self.assertContains(denied, "Képlet, makró, külső vagy aktív hivatkozás", status_code=400)
                self.assertEqual(InvoiceArchive.objects.count(), count)
                self.assertEqual(business_state(), before)
                result = self.run_file(archive(self.profile, source), follow=True)
                self.assertContains(result, "Képlet, makró, külső vagy aktív hivatkozás", status_code=400)
                self.assertNotContains(result, "Sikeres import", status_code=400)
                self.assertEqual(business_state(), before)

        for local in (False, True):
            with self.subTest(local=local):
                source = workbook(f"'{HEADER_SHEET}'!$A$1:$B$3,'{ITEM_SHEET}'!$1:$2", local)
                self.assertEqual(self.upload(file(source)).status_code, 302)
                result = self.run_file(InvoiceArchive.objects.latest("pk"), follow=True)
                self.assertContains(result, "Sikeres import: 1 fejléc, 1 tétel.")

    def test_validation_atomic_order_and_replace(self):
        original = archive_import(self.profile, xlsx(items=[item(), item(line_number="2")]))
        before = business_state()
        invalid = [
            (xlsx(edit=lambda b: b[HEADER_SHEET].delete_cols(3)), "Hiányzó oszlop"),
            (xlsx(edit=lambda b: setattr(b[ITEM_SHEET]["A1"], "value", "Ismeretlen")), "Ismeretlen oszlop"),
            (xlsx(edit=lambda b: setattr(b[ITEM_SHEET]["B1"], "value", ITEM[0].label)), "Ismételt oszlop"),
            (xlsx(edit=lambda b: b.create_sheet("Harmadik")), "Pontosan a két NAV-munkalap"),
            (xlsx(items=[]), "Üres munkalap"),
            (xlsx([header(), header()]), "Ismételt számlakulcs"),
            (xlsx(items=[item(invoice_number="próbA-0001")]), "A tételhez nincs fejléc"),
            (xlsx([header(), header(invoice_number="Másik")]), "A számlához nincs tétel"),
            (xlsx(items=[item(), item(line_number="01")]), "Ismételt tételsorszám"),
            (xlsx(items=[item(), item(line_number=0)]), "Sor: 3 · Mező: Tétel sorszáma"),
            (xlsx([header(issued=datetime(2026, 1, 2) + timedelta(seconds=1))]), "időt tartalmazó"),
        ]
        for data, expected in invalid:
            broken = archive(self.profile, data)
            self.assertContains(self.run_file(broken), expected, status_code=400)
            self.assertEqual(business_state(), before)
        good = archive(self.profile, xlsx([header(seller_name="Cserélt fejléc")]))
        with patch("gazda.invoice_import.Partner.objects.get_or_create", side_effect=DatabaseError(SENTINEL)):
            self.assertContains(self.run_file(good), "Próbálkozzon újra", status_code=400)
        self.assertEqual(business_state(), before)
        invoice = Invoice.objects.get()
        self.assertEqual(self.client.post(reverse("invoice_delete", args=[invoice.pk])).status_code, 400)
        self.assertEqual(self.client.post(reverse("invoice_delete", args=[invoice.pk]), {"confirm": "on"}).status_code, 302)
        self.assertEqual(self.client.get(reverse("invoice_detail", args=[invoice.pk])).status_code, 404)
        result = self.run_file(good, broken, original, follow=True)
        self.assertContains(result, "Sikeres import", count=2)
        self.assertContains(result, "időt tartalmazó")
        invoice.refresh_from_db()
        self.assertFalse(invoice.isDeleted)
        self.assertEqual(invoice.seller_name, "Cserélt fejléc")
        self.assertEqual(list(invoice.items.values_list("line_number", flat=True)), ["1"])

    def test_partner_manual_preservation_recreation_and_cascade(self):
        archive_import(self.profile)
        create = reverse("partner_new")
        values = {"seller_name": "Kézi partner", "seller_taxpayer": "00120000", "seller_country": "HU"}
        self.assertEqual(self.client.post(create, values).status_code, 302)
        self.assertContains(self.client.post(create, values), "Ez a törzsszám már szerepel", status_code=400)
        self.assertContains(self.client.post(create, values | {"seller_taxpayer": "00x"}),
                            "Pontosan 8 számjegy", status_code=400)
        Partner.objects.filter(seller_taxpayer="00120000").delete()
        partner = Partner.objects.get()
        self.assertEqual(self.client.post(reverse("partner_edit", args=[partner.pk]),
                                          values | {"seller_taxpayer": partner.seller_taxpayer}).status_code, 302)
        newer = archive(self.profile, xlsx([header(seller_name="Gépi", seller_country="DE", seller_city="Új")]))
        self.assertEqual(self.run_file(newer).status_code, 302)
        partner.refresh_from_db()
        self.assertEqual((partner.seller_name, partner.seller_country, partner.seller_city),
                         ("Kézi partner", "HU", None))
        invoice_image = list(Invoice.objects.values())
        self.assertEqual(self.client.post(reverse("partner_delete", args=[partner.pk]),
                                          {"confirm": "on"}).status_code, 302)
        self.assertEqual(list(Invoice.objects.values()), invoice_image)
        self.assertEqual(self.run_file(newer).status_code, 302)
        self.assertEqual(Partner.objects.get().seller_name, "Gépi")
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(reverse("account_delete", args=[self.user.pk]),
                                          {"confirmation": confirmation(self.user, self.admin), "email": self.user.email}).status_code, 302)
        self.assertFalse(FarmerProfile.objects.filter(pk=self.profile.pk).exists())
        for model in (Invoice, InvoiceItem, Partner, InvoiceArchive):
            self.assertFalse(model.objects.exists())

    def test_search_all_fields_and_pagination(self):
        headers, items = series(28)
        headers[0].update(gross_huf="10")
        headers[1].update(gross_huf="2")
        headers[2].update(gross_huf=None)
        items[0].update(quantity="11", description="ismétlő")
        items[1].update(quantity="3")
        items[2].update(quantity=None)
        items.append(item(invoice_number=headers[0]["invoice_number"], line_number="5", quantity="-10",
                          description="többször ismétlő"))
        archive_import(self.profile, xlsx(headers, items))
        url = reverse("invoice_list")
        self.assertEqual(len(self.client.get(url, {"page": 2}).context["page_obj"]), 3)
        for key, direction, expected in (
                ("f_gross_huf", "desc", [0, 1]), ("t_quantity", "asc", [0]),
                ("t_quantity", "desc", [1]), ("f_issued", "desc", [0, 1, 2])):
            result = self.client.get(url, {"sort": key, "dir": direction})
            self.assertEqual([x.invoice_number for x in result.context["page_obj"]][:len(expected)],
                             [headers[x]["invoice_number"] for x in expected])
        for params, expected in (
            ({"field": "t_description", "q": "ismétl"}, 1),
            ({"field": "t_quantity", "q": "-1e1"}, 1),
            ({"field": "t_quantity", "q": "0"}, 0),
            ({"field": "t_quantity", "missing": "1"}, 1),
            ({"field": "f_small_taxpayer", "q": "Nem"}, 28),
            ({"field": "f_issued", "q": "2026-01-02"}, 28),
        ):
            self.assertEqual(self.client.get(url, params).context["page_obj"].paginator.count, expected)
        for query in ("page=0", "page=999", "dir=up", "field=pk", "sort=profile", "q=magában",
                      "field=t_quantity&q=hibás", "field=f_issued&q=2026-01-01T10",
                      "field=f_small_taxpayer&q=talán", "missing=1", "missing=2", "sort=f_issued&sort=f_issued"):
            self.assertEqual(self.client.get(f"{url}?{query}").status_code, 400)
        self.assertContains(self.client.get(url, {"field": "f_seller_name", "q": SENTINEL + "-nincs"}), "Nincs találat")

    def test_every_column_orders_both_ways(self):
        def sample(column, n):
            if column.kind in NUMBERS:
                return ["10", "2", "3"][n]
            if column.kind == "date":
                return f"2026-01-0{n + 1}"
            if column.kind == "flag":
                return bool(n % 2)
            if column.kind == "taxpayer":
                return f"0000000{n}"
            if column.kind == "vat":
                return str(n + 1)
            if column.kind == "county":
                return f"0{n + 1}"
            if column.kind == "country":
                return ["HU", "DE", "AT"][n]
            if column.kind == "currency":
                return ["EUR", "HUF", "USD"][n]
            if column.key == "seller_postal":
                return ["MINTA-Z", "MINTA-B", "MINTA-A"][n]
            return ["minta-Z", "minta-B", "minta-A"][n]

        headers = [{column.key: sample(column, n) for column in HEADER} for n in range(3)]
        items = [{column.key: sample(column, n) for column in ITEM} for n in range(3)]
        archive_import(self.profile, xlsx(headers, items, optional=False))
        saved = list(Invoice.objects.order_by("pk"))
        lines = {line.invoice_id: line for line in InvoiceItem.objects.all()}
        url = reverse("invoice_list")
        for prefix, columns in (("f_", HEADER), ("t_", ITEM)):
            for column in columns:
                def value(invoice):
                    owner = invoice if prefix == "f_" else lines[invoice.pk]
                    raw = getattr(owner, column.key)
                    return Decimal(raw) if column.kind in NUMBERS else raw
                for direction in ("asc", "desc"):
                    with self.subTest(key=column.key, direction=direction):
                        res = self.client.get(url, {"sort": prefix + column.key, "dir": direction})
                        self.assertEqual(res.status_code, 200)
                        expected = sorted(saved, key=value, reverse=direction == "desc")
                        self.assertEqual([x.pk for x in res.context["page_obj"]], [x.pk for x in expected])

    def test_limits_and_package_security(self):
        normal = xlsx()
        files = [file(normal) for _ in range(10)]
        self.assertEqual(self.upload(*files).status_code, 302)
        self.assertEqual(self.run_file(*InvoiceArchive.objects.all()).status_code, 302)
        self.assertEqual(self.upload(*[file(normal) for _ in range(11)]).status_code, 400)
        self.assertEqual(self.run_file(InvoiceArchive.objects.first(), InvoiceArchive.objects.first()).status_code, 400)
        limit = keep_size(normal, MAX_FILE)
        self.assertEqual(len(limit), MAX_FILE)
        self.assertEqual(self.upload(file(limit), file(limit)).status_code, 302)
        self.assertEqual(self.upload(file(limit), file(limit), file(normal)).status_code, 400)
        self.assertEqual(self.upload(file(limit + b"0")).status_code, 400)
        self.assertEqual(self.run_file(*InvoiceArchive.objects.order_by("-size")[:3]).status_code, 400)
        self.assertEqual(InvoiceArchive.objects.count(), 12)
        with ZipFile(BytesIO(normal)) as z:
            bytes_available = MAX_EXPANDED - sum(m.file_size for m in z.infolist())
            members_available = MAX_MEMBERS - len(z.infolist())
        check_package(change_package(normal, extra=[("plus.dat", b"0" * bytes_available)]))
        check_package(change_package(normal, extra=[(f"plus{i}.dat", b"") for i in range(members_available)]))
        encrypted = bytearray(normal)
        # ZIP helyi és központi fejléc titkosításjelzője; nincs valódi titkosított tartalom.
        encrypted[encrypted.index(b"PK\x03\x04") + 6] |= 1
        encrypted[encrypted.index(b"PK\x01\x02") + 8] |= 1
        malformed = [
            b"nincs zip", normal[:-10], bytes(encrypted),
            change_package(normal, extra=[("xl/vbaProject.bin", b"hamis")]),
            change_package(normal, extra=[("xl/externalLinks/externalLink1.xml", b"<x/>")]),
            change_package(normal, extra=[("tovabbi.rels", b'<R TargetMode="External"/>')]),
            change_package(normal, extra=[("rossz.xml", b'<!DOCTYPE x [<!ENTITY z "x">]><x>&z;</x>')]),
            change_package(normal, extra=[("plus.dat", b"0" * (bytes_available + 1))]),
            change_package(normal, extra=[(f"plus{i}.dat", b"") for i in range(members_available + 1)]),
            xlsx(items=[item(description="=SUM(1,2)")]),
        ]
        for index, data in enumerate(malformed):
            with self.subTest(package=index):
                with self.assertRaises(ImportIssue):
                    validate_package(data)
                self.assertEqual(self.upload(file(data)).status_code, 400)
        self.assertEqual(self.upload(file(normal, "minta.xls")).status_code, 400)
        self.assertEqual(self.upload(file(normal), file(b"hibas")).status_code, 400)
        self.assertEqual(InvoiceArchive.objects.count(), 12)

    def test_physical_row_limit_and_blank_rows(self):
        def row_number(n):
            def replace(name, data):
                if name == "xl/worksheets/sheet2.xml":
                    data = data.replace(b'<row r="2">', f'<row r="{n}">'.encode())
                return data
            return replace
        self.assertEqual(len(read_import(change_package(xlsx(), replace=row_number(MAX_ROWS + 1)),
                                         self.profile)[1]), 1)
        with self.assertRaises(ImportIssue) as hit:
            read_import(change_package(xlsx(), replace=row_number(MAX_ROWS + 2)), self.profile)
        self.assertEqual(hit.exception.location.row, MAX_ROWS + 2)

    def test_safe_log_and_version(self):
        self.assertContains(self.client.get(reverse("invoice_archive")), "0.2.0-dev")
        self.assertContains(Client().get(reverse("login")), "0.2.0-dev")
        self.upload(file(b"nem zip", SENTINEL + ".xlsx"))
        self.client.get(reverse("invoice_list"), {"field": "t_quantity", "q": SENTINEL})
        with patch("gazda.invoice_import.Partner.objects.get_or_create", side_effect=DatabaseError(SENTINEL)):
            self.run_file(archive(self.profile))
        lines = Path(settings.MAIR_LOG_PATH).read_text()
        self.assertIn("xlsx_import_íráshiba", lines)
        self.assertIn("xlsx_feltöltési_hiba", lines)
        self.assertNotIn(SENTINEL, lines)
        self.assertNotIn("K%C3%BCls", lines)


class MAIR005Concurrency(TransactionTestCase):
    def test_parallel_reimport_has_one_business_key_and_one_item(self):
        user, profile = account("parhuzam")
        file = archive(profile)
        phones = [Client(), Client()]
        for client in phones:
            client.force_login(user)

        def run(client):
            try:
                return client.post(reverse("invoice_run"), {"ids": [file.pk]}).status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as clients:
            outcomes = list(clients.map(run, phones))
        self.assertIn(302, outcomes)
        self.assertTrue(set(outcomes) <= {302, 400})
        self.assertEqual(phones[0].post(reverse("invoice_run"), {"ids": [file.pk]}).status_code, 302)
        self.assertEqual((Invoice.objects.count(), InvoiceItem.objects.count(), Partner.objects.count()), (1, 1, 1))
