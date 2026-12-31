#!/usr/bin/env python3
"""500 számla és pontosan 50 000 tétel: helyi, elszigetelt erőforrásmérés."""
from pathlib import Path
import os
import resource
import secrets
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]


def main():
    sys.path.insert(0, str(ROOT))
    with tempfile.TemporaryDirectory(prefix="mair005-meres-") as directory:
        path = Path(directory)
        os.environ.update(
            DJANGO_SETTINGS_MODULE="mair.settings", MAIR_DB_PATH=str(path / "measure.sqlite3"),
            MAIR_LOG_PATH=str(path / "errors.jsonl"), MAIR_MAIL_PATH=str(path / "mail"),
            MAIR_SECRET_KEY=secrets.token_urlsafe(48), MAIR_SETUP_CODE=secrets.token_urlsafe(24),
        )
        import django
        django.setup()
        from django.core.management import call_command
        from gazda.invoice_import import read_import, save_import, validate_package
        from gazda.models import Invoice, InvoiceArchive, InvoiceItem, Partner
        from gazda.tests.nav_fixtures import PROFILE, header, xlsx
        from gazda.tests.test_mair005 import account

        call_command("migrate", interactive=False, verbosity=0)
        _, profile = account("meres")
        headers = [header(invoice_number=f"Minta-{i:06}", buyer_taxpayer=PROFILE["taxpayer_id"],
                          buyer_vat=PROFILE["vat_code"], buyer_county=PROFILE["county_code"])
                   for i in range(500)]
        articles = ({"invoice_number": sheet["invoice_number"], "seller_taxpayer": sheet["seller_taxpayer"],
                     "buyer_taxpayer": PROFILE["taxpayer_id"],
                     "line_number": n, "quantity": "-0.0000001", "description": "Szintetikus minta"}
                    for sheet in headers for n in range(1, 101))
        source = xlsx(headers, articles)
        t0 = perf_counter()
        validate_package(source)
        uploaded = InvoiceArchive.objects.create(profile=profile, filename="minta-meres.xlsx",
                                                 content=source, size=len(source))
        t1 = perf_counter()
        invoices, items, warnings = read_import(source, profile)
        t2 = perf_counter()
        save_import(profile, uploaded.pk, invoices, items)
        t3 = perf_counter()
        assert (Invoice.objects.count(), InvoiceItem.objects.count(), Partner.objects.count(),
                len(warnings)) == (500, 50_000, 1, 0)
        print(f"SQLite, {len(source):,} bájtos XLSX, 500 fejléc, 50 000 tétel, 1 partner")
        print(f"Archív ellenőrzés és mentés: {t1 - t0:.3f} s")
        print(f"Import olvasás és validálás: {t2 - t1:.3f} s")
        print(f"Import írási tranzakció: {t3 - t2:.3f} s")
        print(f"Teljes import: {t3 - t1:.3f} s")
        print(f"Csúcs RSS (Linux): {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.1f} MiB")
        print(f"SQLite (archívummal együtt): {(path / 'measure.sqlite3').stat().st_size / 2**20:.1f} MiB")


if __name__ == "__main__":
    main()
