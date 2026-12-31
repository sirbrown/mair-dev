"""Profilhoz kötött adózási felületek."""
from dataclasses import asdict
from functools import wraps
import re
from unicodedata import category
from urllib.parse import urlencode

from django import forms
from django.core.paginator import Paginator
from django.core.files.uploadhandler import FileUploadHandler, StopUpload
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import Exists, F, OuterRef, Subquery
from django.db.models.functions import Collate
from django.http import HttpResponse, HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import content_disposition_header

from .apps import DECIMAL_COLLATION
from .error_tracking import mark_error
from .forms import text
from .invoice_import import (MAX_FILE, MAX_FILES, MAX_TOTAL, NUMBERS, ImportIssue,
                             Location, validate_package, convert, read_import, save_import)
from .invoice_schema import HEADER, ITEM, PARTNER
from .models import Account, FarmerProfile, Invoice, InvoiceArchive, InvoiceItem, Partner
from .views import error_page, not_found

METHODS = {
    "invoice_archive": ("GET",), "invoice_upload": ("POST",), "invoice_run": ("POST",),
    "invoice_download": ("GET",), "archive_delete": ("POST",),
    "invoice_list": ("GET",), "invoice_detail": ("GET",), "invoice_delete": ("POST",),
    "partner_list": ("GET",), "partner_new": ("GET", "POST"), "partner_edit": ("GET", "POST"),
    "partner_delete": ("POST",),
}


class UploadLimit(FileUploadHandler):
    def __init__(self, request):
        super().__init__(request)
        self.total = self.files = self.current = 0
        self.error = ""

    def reject(self, message):
        self.error = message
        raise StopUpload(connection_reset=True)

    def new_file(self, field_name, file_name, content_type, content_length, *args, **kwargs):
        self.files += 1
        self.current = 0
        if self.files > MAX_FILES or field_name != "files":
            self.reject("Legfeljebb tíz fájl adható meg a Fájlok mezőben.")
        if content_length and content_length > MAX_FILE:
            self.reject("Egy fájl legfeljebb 10 MiB lehet.")

    def receive_data_chunk(self, raw_data, start):
        self.current += len(raw_data)
        self.total += len(raw_data)
        if self.current > MAX_FILE or self.total > MAX_TOTAL:
            self.reject("Egy fájl legfeljebb 10 MiB, a feltöltés összesen legfeljebb 20 MiB lehet.")
        return raw_data

    def file_complete(self, file_size):
        return None


def tax_gate(request, page):
    if not request.user.is_authenticated or not request.user.is_active:
        return redirect("login")
    if request.user.role not in (Account.Role.USER, Account.Role.ADMIN):
        return error_page(request, 403, "Hozzáférés megtagadva", "A funkció nem érhető el.")
    if request.method not in METHODS[page]:
        return HttpResponseNotAllowed(METHODS[page])
    request.tax_profile = FarmerProfile.objects.filter(owner=request.user).first()
    if request.tax_profile is None:
        return error_page(request, 403, "Gazdálkodói profil szükséges",
                          "A folytatáshoz rögzítse a saját gazdálkodói profilját.", back="profile")
    request.tax_menu = ("archive" if page.startswith(("invoice_archive", "invoice_upload", "invoice_run",
                                                     "invoice_download", "archive_delete"))
                        else "partner" if page.startswith("partner") else "invoice")
    if page == "invoice_upload":
        request.tax_upload = UploadLimit(request)
        request.upload_handlers.insert(0, request.tax_upload)
    return None


def private_object(model, *, archive=False, include_content=False):
    def decorate(view):
        @wraps(view)
        def wrapped(request, pk):
            qs = model.objects.filter(profile=request.tax_profile)
            if archive and not include_content:
                qs = qs.defer("content")
            if model is Invoice:
                qs = qs.filter(isDeleted=False)
            try:
                obj = qs.get(pk=pk)
            except model.DoesNotExist:
                return not_found(request)
            return view(request, obj)
        return wrapped
    return decorate


class MultipleFiles(forms.FileField):
    def clean(self, values, initial=None):
        if not values:
            raise forms.ValidationError("Válasszon legalább egy XLSX-fájlt.")
        return values


class UploadForm(forms.Form):
    files = MultipleFiles(label="XLSX-fájlok", widget=forms.ClearableFileInput(attrs={"accept": ".xlsx"}))
    incoming = forms.BooleanField(label="Megerősítem, hogy ezek bejövő teljes NAV-exportok.")


UploadForm.base_fields["files"].widget.allow_multiple_selected = True
UploadForm.base_fields["files"].widget.attrs["multiple"] = True


class ConfirmForm(forms.Form):
    confirm = forms.BooleanField(label="Megerősítem a törlést.")


def archive_context(request, **context):
    return {"archives": InvoiceArchive.objects.filter(profile=request.tax_profile).defer("content")
            .order_by("-uploaded_at", "-pk"), "upload_form": UploadForm(), **context}


def archive_list(request):
    report = request.session.pop("invoice_report", None)
    if report and report["profile"] != request.tax_profile.pk:
        report = None
    return render(request, "gazda/invoice_archive.html", archive_context(request, report=report))


def download_name(name):
    name = "".join(c for c in name.replace("\\", "/").rsplit("/", 1)[-1]
                   if not category(c).startswith("C")).strip(" .")
    return name if name.lower().endswith(".xlsx") else "nav-export.xlsx"


def upload(request):
    form = UploadForm(request.POST, request.FILES)
    valid = form.is_valid()
    files = request.FILES.getlist("files")
    report = None
    if request.tax_upload.error:
        form.add_error("files", request.tax_upload.error)
    elif valid:
        if len(files) > MAX_FILES or sum(f.size for f in files) > MAX_TOTAL or set(request.FILES) != {"files"}:
            form.add_error("files", "Érvénytelen fájlszám vagy méret.")
        else:
            verified, errors = [], []
            for index, file in enumerate(files, 1):
                try:
                    if not file.name.lower().endswith(".xlsx"):
                        raise ImportIssue("Csak .xlsx fájl fogadható el.")
                    content = file.read(MAX_FILE + 1)
                    validate_package(content)
                    verified.append(InvoiceArchive(profile=request.tax_profile, filename=file.name,
                                                   size=len(content), content=content))
                except ImportIssue as exc:
                    errors.append({"archive_id": "–", "index": index,
                                   "issue": asdict(exc.location)})
            report = {"entries": errors} if errors else None
            if errors:
                form.add_error("files", "Legalább egy fájl formátuma érvénytelen; a köteg nem került az archívumba.")
            else:
                try:
                    with transaction.atomic():
                        InvoiceArchive.objects.bulk_create(verified)
                except DatabaseError:
                    form.add_error("files", "Az archívum most nem menthető. Próbálkozzon újra.")
                    identifier = mark_error(request, "archív_írás", status=503)
                    return render(request, "gazda/invoice_archive.html",
                                  archive_context(request, upload_form=form, identifier=identifier), status=503)
                request.session["invoice_report"] = {"profile": request.tax_profile.pk, "uploads": len(verified)}
                return redirect(reverse("invoice_archive") + "#eredmeny")
    identifier = mark_error(request, "xlsx_feltöltési_hiba", status=400)
    return render(request, "gazda/invoice_archive.html",
                  archive_context(request, upload_form=form, report=report, identifier=identifier), status=400)


@private_object(InvoiceArchive, archive=True, include_content=True)
def download(request, archive):
    response = HttpResponse(archive.content,
                            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = content_disposition_header(True, download_name(archive.filename))
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


def deletion(request, obj, title, back, action):
    form = ConfirmForm(request.POST)
    if form.is_valid():
        try:
            action()
        except DatabaseError:
            form.add_error(None, "A törlés nem történt meg. Próbálkozzon újra.")
            status = 503
        else:
            return redirect(back)
    else:
        status = 400
    identifier = mark_error(request, "törlés_megerősítése" if status == 400 else "törlési_íráshiba",
                            status=status)
    return render(request, "gazda/tax_form.html", dict(
        title=title, form=form, back=reverse(back), identifier=identifier), status=status)


@private_object(InvoiceArchive, archive=True)
def archive_delete(request, archive):
    return deletion(request, archive, "Archív fájl törlése", "invoice_archive", archive.delete)


def run_import(request):
    ids = request.POST.getlist("ids")
    archives = InvoiceArchive.objects.filter(profile=request.tax_profile)
    if not ids or len(ids) > 10 or len(set(ids)) != len(ids) or any(
        not re.fullmatch(r"[1-9][0-9]{0,18}", pk) or int(pk) > 2**63 - 1 for pk in ids
    ):
        message = ("Nincs kijelölt fájl. Jelöljön ki legalább egy fájlt." if not ids
                   else "Válasszon legfeljebb tíz különböző érvényes fájlazonosítót.")
        identifier = mark_error(request, "xlsx_kijelölési_hiba", status=400)
        return render(request, "gazda/invoice_archive.html",
                      archive_context(request, selection_error=message, identifier=identifier), status=400)
    selection = list(archives.filter(pk__in=ids).order_by("uploaded_at", "pk").values_list("pk", "size"))
    if len(selection) != len(ids):
        return not_found(request)
    if sum(size for _, size in selection) > MAX_TOTAL:
        identifier = mark_error(request, "xlsx_kijelölési_méret", status=400)
        return render(request, "gazda/invoice_archive.html", archive_context(
            request, selection_error="A kijelölt fájlok összesen legfeljebb 20 MiB-osak lehetnek.",
            identifier=identifier), status=400)
    entries = []
    for pk, _ in selection:
        entry = {"archive_id": pk}
        try:
            file = archives.only("content", "filename", "size").get(pk=pk)
            if (not file.filename.lower().endswith(".xlsx") or file.size > MAX_FILE
                    or file.size != len(file.content)):
                raise ImportIssue("Érvénytelen archív fájlformátum vagy méret.")
            headers, items, warnings = read_import(file.content, request.tax_profile)
            save_import(request.tax_profile, pk, headers, items)
            entry.update(headers=len(headers), items=sum(map(len, items.values())),
                         warnings=[asdict(w) for w in warnings])
        except ImportIssue as exc:
            entry.update(issue=asdict(exc.location),
                         identifier=mark_error(request, "xlsx_adathiba", status=400))
        except InvoiceArchive.DoesNotExist:
            entry.update(issue=asdict(Location("Az archív fájl már nem érhető el.")),
                         identifier=mark_error(request, "xlsx_archív_nem_található", status=404))
        except Exception:
            # Atomi blokk után, nyers kivételüzenet vagy forrásadat nélkül.
            entry.update(issue=asdict(Location("Az import mentése nem sikerült. Próbálkozzon újra.")),
                         identifier=mark_error(request, "xlsx_import_íráshiba", status=503))
        entries.append(entry)
    report = {"profile": request.tax_profile.pk, "entries": entries}
    if not any("headers" in entry for entry in entries):
        return render(request, "gazda/invoice_archive.html", archive_context(request, report=report), status=400)
    request.session["invoice_report"] = report
    return redirect(reverse("invoice_archive") + "#eredmeny")


FIELDS = {prefix + column.key: (prefix == "t_", column)
          for prefix, columns in (("f_", HEADER), ("t_", ITEM)) for column in columns}


def sort_expr(name, column):
    return Collate(F(name), DECIMAL_COLLATION) if column.kind in NUMBERS else F(name)


def invoice_list(request):
    params = request.GET
    field = params.get("field", "")
    sort = params.get("sort", "f_issued")
    direction = params.get("dir", "desc")
    query = params.get("q", "")
    missing = params.get("missing", "")
    page = params.get("page", "1")
    if (set(params) - {"field", "q", "sort", "dir", "missing", "page"}
            or any(len(v) != 1 for _, v in params.lists())
            or sort not in FIELDS or (field and field not in FIELDS)
            or direction not in {"asc", "desc"} or missing not in {"", "1"}
            or (not field and (query.strip() or missing)) or (missing and query.strip())
            or not re.fullmatch(r"[1-9][0-9]{0,8}", page)):
        return search_error(request)
    invoices = Invoice.objects.filter(profile=request.tax_profile, isDeleted=False)
    if field and (query.strip() or missing):
        item_level, column = FIELDS[field]
        if missing:
            lookup = {column.key + "__isnull": True}
        else:
            try:
                kind = column.kind
                if kind in NUMBERS or kind in {"date", "flag"}:
                    value = convert(query, column._replace(required=True))
                    lookup = {column.key: value}
                else:
                    lookup = {column.key + "__icontains": query.strip()}
            except ValueError:
                return search_error(request)
        if item_level:
            invoices = invoices.filter(Exists(InvoiceItem.objects.filter(invoice=OuterRef("pk"), **lookup)))
        else:
            invoices = invoices.filter(**lookup)
    item_level, column = FIELDS[sort]
    if item_level:
        subquery = InvoiceItem.objects.filter(invoice=OuterRef("pk"), **{column.key + "__isnull": False})
        subquery = subquery.order_by(sort_expr(column.key, column).asc(), "pk").values(column.key)[:1]
        invoices = invoices.annotate(sort_value=Subquery(subquery))
        expr = sort_expr("sort_value", column)
    else:
        expr = sort_expr(column.key, column)
    invoices = invoices.order_by(getattr(expr, direction)(nulls_last=True), "pk")
    paginator = Paginator(invoices, 25)
    if int(page) > paginator.num_pages:
        return search_error(request)
    page_obj = paginator.page(int(page))
    retained = params.copy()
    retained.pop("page", None)
    return render(request, "gazda/invoice_list.html", {
        "page_obj": page_obj, "fields": FIELDS, "field": field, "sort": sort, "direction": direction,
        "query": query, "missing": missing, "filtered": bool(field and (query.strip() or missing)),
        "previous": "?" + urlencode({**retained.dict(), "page": page_obj.number - 1}),
        "next": "?" + urlencode({**retained.dict(), "page": page_obj.number + 1}),
    })


def search_error(request):
    return error_page(request, 400, "Érvénytelen keresés",
                      "Ellenőrizze a mezőt, az értéket, a rendezést és az oldalszámot.", back="invoice_list")


@private_object(Invoice)
def invoice_detail(request, invoice):
    return render(request, "gazda/invoice_detail.html", {
        "invoice": invoice, "header": [(col.label, getattr(invoice, col.key)) for col in HEADER],
        "columns": ITEM, "items": ([getattr(item, col.key) for col in ITEM] for item in
                                    invoice.items.order_by(sort_expr("line_number", ITEM[5]), "pk").iterator()),
    })


@private_object(Invoice)
def invoice_delete(request, invoice):
    return deletion(request, invoice, "Számla töröltnek jelölése", "invoice_list",
                    lambda: Invoice.objects.filter(profile=request.tax_profile, pk=invoice.pk)
                    .update(isDeleted=True))


class PartnerForm(forms.Form):
    seller_name = text("Név", limit=255)
    seller_taxpayer = text("Adószám (törzsszám)", limit=8, numeric=True, pattern=r"\A[0-9]{8}\Z", hint="Pontosan 8 számjegy.")
    seller_vat = text("ÁFA-kód", limit=1, numeric=True, pattern=r"\A[0-9]\Z", hint="Pontosan 1 számjegy.")
    seller_county = text("Megyekód", limit=2, numeric=True, pattern=r"\A[0-9]{2}\Z", hint="Pontosan 2 számjegy.")
    seller_country = text("Országkód", limit=2, pattern=r"\A[A-Z]{2}\Z", hint="Két nagybetű, például HU.")
    seller_postal = text("Irányítószám", limit=10, pattern=r"\A[A-Z0-9][A-Z0-9 \t\n\r-]{1,8}[A-Z0-9]\Z", hint="3–10 karakter; kezdő és záró nagybetű vagy számjegy.")
    seller_city = text("Település", limit=255)
    seller_address = text("Többi címadat", limit=255)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for key in ("seller_vat", "seller_county", "seller_country", "seller_postal", "seller_city", "seller_address"):
            self.fields[key].required = False


def partner_list(request):
    return render(request, "gazda/partners.html", {"partners": Partner.objects.filter(
        profile=request.tax_profile).order_by("seller_name", "pk")})


def partner_form(request, partner=None):
    form = PartnerForm(request.POST if request.method == "POST" else None,
                       initial={column.key: getattr(partner, column.key) for column in PARTNER} if partner else {})
    status = 200
    identifier = None
    if request.method == "POST":
        status = 400
        if form.is_valid():
            values = {key: value or None for key, value in form.cleaned_data.items()}
            try:
                with transaction.atomic():
                    if partner:
                        updated = Partner.objects.filter(profile=request.tax_profile, pk=partner.pk).update(
                            manual=True, **values)
                        if not updated:
                            return not_found(request)
                    else:
                        Partner.objects.create(profile=request.tax_profile, manual=True, **values)
            except IntegrityError:
                form.add_error("seller_taxpayer", "Ez a törzsszám már szerepel a partnernyilvántartásban.")
            except DatabaseError:
                status = 503
                form.add_error(None, "A partner mentése nem sikerült. Próbálkozzon újra.")
            else:
                return redirect("partner_list")
        identifier = mark_error(request, "partner_űrlaphiba" if status == 400 else "partner_íráshiba", status=status)
    return render(request, "gazda/tax_form.html", {
        "title": "Partner módosítása" if partner else "Új partner",
        "form": form, "back": reverse("partner_list"), "identifier": identifier,
    }, status=status)


@private_object(Partner)
def partner_edit(request, partner):
    return partner_form(request, partner)


@private_object(Partner)
def partner_delete(request, partner):
    return deletion(request, partner, "Partner törlése", "partner_list", partner.delete)
