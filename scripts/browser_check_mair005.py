#!/usr/bin/env python3
"""A MAIR-005 böngészős szerződése (Chromium, helyi és szintetikus)."""
import argparse
from pathlib import Path
import os
import secrets
import socket
import subprocess
import sys
import tempfile
from urllib.parse import urlencode

from playwright.sync_api import expect, sync_playwright

from browser_check import ROOT, csrf, login, screen, start, stop, tab_to

os.environ["OPENPYXL_LXML"] = "False"
sys.path.insert(0, str(ROOT))
from gazda.tests.nav_fixtures import PROFILE, SENTINEL, header, item, series, xlsx

PASSWORD = "MintaJelszo005"
ARCHIVE = "/adozas/szamla-import/"
INVOICES = "/adozas/szamlak/"
PARTNERS = "/adozas/partnerek/"
NUMBER = "PróbA-0001"


def identity(label):
    return {"email": f"{label}@example.test", "password": PASSWORD}


def request(page, base, path, method="GET", form=None, *, protected=True):
    headers = {"X-CSRFToken": csrf(page)} if method == "POST" and protected else {}
    data = None
    if form is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        data = urlencode(form, doseq=True)
    return page.request.fetch(base + path, method=method, data=data, headers=headers, max_redirects=0)


def upload(page, spec):
    page.get_by_label("XLSX-fájlok").set_input_files([
        {"name": name, "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         "buffer": source} for name, source in spec
    ])
    page.get_by_label("Megerősítem, hogy ezek bejövő").check()
    page.get_by_role("button", name="Feltöltés", exact=True).click()


def imported(page, ids):
    for identifier in ids:
        page.locator(f'input[name=ids][value="{identifier}"]').check()
    page.get_by_role("button", name="Kijelöltek importálása").click()


def delete(scope):
    scope.locator("summary").click()
    scope.get_by_label("Megerősítem a törlést.").check()
    scope.get_by_role("button", name="Törlés megerősítése").click()


def keyboard_region(page, name, require_overflow=True):
    region = page.get_by_role("region", name=name)
    page.locator("main").focus()
    tab_to(page, region)
    assert region.evaluate("el => el.matches(':focus-visible')")
    if require_overflow:
        assert region.evaluate("el => el.scrollWidth > el.clientWidth")
        page.keyboard.press("End")
        # A régió az oldal helyett saját görgetősávot ad.
        assert region.evaluate("el => getComputedStyle(el).overflowX === 'auto'")


def scenario(browser, width, base, output):
    guest, empty, own, other = (browser.new_context(viewport={"width": width, "height": 900})
                                for _ in range(4))
    try:
        g, e, p, a = (context.new_page() for context in (guest, empty, own, other))
        for path in (ARCHIVE, INVOICES, PARTNERS, PARTNERS + "uj/"):
            assert g.goto(base + path).ok
            expect(g).to_have_url(base + "/belepes/")
        login(e, base, identity("profil-nelkul"))
        response = e.goto(base + ARCHIVE)
        assert response.status == 403
        expect(e.get_by_role("link", name="Gazdálkodói profil megnyitása")).to_have_attribute("href", "/profil/")
        login(p, base, identity("gazda"))
        login(a, base, identity("admin"))

        p.goto(base + ARCHIVE)
        screen(p)
        expect(p.get_by_text("Az archívum üres.", exact=False)).to_be_visible()
        expect(p.get_by_role("link", name="Számla import")).to_have_attribute("aria-current", "page")
        p.goto(base + INVOICES)
        expect(p.get_by_text("Nincs megjeleníthető számla.", exact=False)).to_be_visible()
        p.goto(base + PARTNERS)
        expect(p.get_by_text("Nincs nyilvántartott partner.", exact=False)).to_be_visible()
        p.goto(base + ARCHIVE)
        assert request(p, base, ARCHIVE + "feltoltes/", "POST", {}, protected=False).status == 403
        assert request(p, base, ARCHIVE + "feltoltes/", "PUT").status == 405
        assert request(p, base, ARCHIVE + "import/", "POST", {}).status == 400
        matching_item = dict(buyer_taxpayer=PROFILE["taxpayer_id"])
        archive_a = xlsx(items=[item(**matching_item),
                                item(line_number="2", description="Régi külön sor", **matching_item)])
        archive_b = xlsx([header(seller_name="Későbbi fejléc", buyer_taxpayer=PROFILE["taxpayer_id"],
                                 buyer_vat=PROFILE["vat_code"], buyer_county=PROFILE["county_code"])])
        bad = xlsx(items=[item(line_number=0)])
        upload(p, [("minta.xlsx", archive_a), ("minta.xlsx", archive_b), ("hibas.xlsx", bad)])
        expect(p.get_by_role("status")).to_contain_text("3 fájl az archívumba került")
        expect(p.get_by_role("cell", name="minta.xlsx", exact=True)).to_have_count(2)
        expect(p.get_by_role("columnheader", name="Feltöltve (helyi idő)")).to_be_visible()
        keyboard_region(p, "Archív fájlok táblázata", width == 360)
        ids = p.locator("input[name=ids]").evaluate_all("elements => elements.map(el => el.value)")
        broken, newer, old = ids
        with p.expect_download() as downloaded:
            p.get_by_role("link", name=f"{old}. fájl letöltése").click()
        assert downloaded.value.path().read_bytes() == archive_a
        expect(p.locator("input[name=ids]")).to_have_count(3)

        p.goto(base + INVOICES)
        expect(p.get_by_text("Nincs megjeleníthető számla.", exact=False)).to_be_visible()
        p.goto(base + ARCHIVE)
        imported(p, [broken])
        expect(p.get_by_role("alert").filter(has_text="Munkalap:")).to_contain_text("Sor: 2 · Mező: Tétel sorszáma")
        p.screenshot(path=output / f"import-hiba-{width}.png", full_page=True,
                     mask=[p.locator("code")])
        imported(p, [old])
        expect(p.get_by_text("Sikeres import: 1 fejléc, 2 tétel.")).to_be_visible()
        p.get_by_text("Figyelmeztetések (1)").click()
        expect(p.get_by_text("A vevő adószáma hiányzik vagy eltér", exact=False)).to_be_visible()
        p.goto(base + INVOICES)
        detail_link = p.get_by_role("link", name=NUMBER, exact=True)
        detail_path = detail_link.get_attribute("href")
        detail_link.click()
        expect(p.get_by_text("Régi külön sor")).to_be_visible()
        keyboard_region(p, "Számlatételek táblázata")
        screen(p)
        expect(p.get_by_role("link", name="Számlák", exact=True)).to_have_attribute("aria-current", "location")
        p.screenshot(path=output / f"szamlareszlet-{width}.png", full_page=True)
        delete(p.get_by_role("region", name="Számla törlése"))
        expect(p.get_by_text("Nincs megjeleníthető számla.", exact=False)).to_be_visible()
        p.goto(base + ARCHIVE)
        imported(p, [newer])
        expect(p.get_by_text("Sikeres import: 1 fejléc, 1 tétel.")).to_be_visible()
        p.get_by_text("Figyelmeztetések (1)").click()
        expect(p.get_by_text("Munkalap: Tétel adatok · Sor: 2 · Mező: Vevő adószáma (törzsszám)",
                             exact=False)).to_contain_text("A vevő törzsszáma hiányzik vagy eltér")
        expect(p.get_by_text("A vevő adószáma hiányzik vagy eltér", exact=False)).to_have_count(0)
        screen(p)
        p.screenshot(path=output / f"import-tetel-figyelmeztetes-{width}.png", full_page=True)
        delete(p.get_by_role("row").filter(has=p.get_by_role("link", name=f"{old}. fájl letöltése")))
        assert request(p, base, ARCHIVE + f"{old}/letoltes/").status == 404
        p.goto(base + detail_path)
        expect(p.get_by_text("Későbbi fejléc", exact=True).first).to_be_visible()
        expect(p.get_by_text("Régi külön sor")).to_have_count(0)

        p.goto(base + PARTNERS)
        expect(p.get_by_role("link", name="Partnernyilvántartás", exact=True)).to_have_attribute("aria-current", "page")
        auto_partner_path = p.get_by_role("link", name="Későbbi fejléc").get_attribute("href")
        p.get_by_role("link", name="Új partner").click()
        for label, value in (("Név:", "Kézi minta"), ("Adószám (törzsszám):", "00077777")):
            target = p.get_by_label(label, exact=True)
            tab_to(p, target)
            p.keyboard.insert_text(value)
        p.get_by_role("button", name="Mentés").click()
        expect(p.get_by_role("link", name="Kézi minta")).to_be_visible()
        p.get_by_role("link", name="Új partner").click()
        p.get_by_label("Név:", exact=True).fill("Ütköző minta")
        p.get_by_label("Adószám (törzsszám):", exact=True).fill("00077777")
        p.get_by_role("button", name="Mentés").click()
        expect(p.get_by_role("alert")).to_contain_text("Ellenőrizze")
        duplicate = p.get_by_label("Adószám (törzsszám):", exact=True)
        expect(duplicate).to_have_attribute("aria-invalid", "true")
        described = duplicate.get_attribute("aria-describedby").split()
        assert "Ez a törzsszám már szerepel" in " ".join(
            p.locator(f"#{key}").inner_text() for key in described)
        screen(p)
        p.goto(base + auto_partner_path)
        p.get_by_role("button", name="Mentés").click()
        expect(p.get_by_role("link", name="Későbbi fejléc")).to_be_visible()
        p.goto(base + auto_partner_path)
        p.get_by_label("Név:", exact=True).fill("Kézi javítás")
        p.get_by_role("button", name="Mentés").click()
        p.goto(base + ARCHIVE)
        imported(p, [newer])
        p.goto(base + PARTNERS)
        expect(p.get_by_role("link", name="Kézi javítás")).to_be_visible()
        delete(p.get_by_role("row").filter(has_text="Kézi javítás"))
        expect(p.get_by_role("link", name="Kézi javítás")).to_have_count(0)
        p.goto(base + detail_path)
        expect(p.get_by_text("Későbbi fejléc", exact=True).first).to_be_visible()

        extra = xlsx(*series(26))
        p.goto(base + ARCHIVE)
        upload(p, [("lapozas.xlsx", extra)])
        extra_id = p.locator("input[name=ids]").first.get_attribute("value")
        imported(p, [extra_id])
        p.goto(base + INVOICES)
        p.get_by_label("Rendezési mező").select_option("t_quantity")
        p.get_by_label("Rendezés iránya").select_option("asc")
        p.get_by_role("button", name="Keresés és rendezés").click()
        expect(p.get_by_role("row")).to_have_count(26)
        p.get_by_role("link", name="Következő oldal").click()
        expect(p.get_by_role("row")).to_have_count(3)
        p.get_by_label("Keresési mező").select_option("t_description")
        p.get_by_label("Keresett érték").fill("nem szerepel " + SENTINEL)
        p.get_by_role("button", name="Keresés és rendezés").click()
        expect(p.get_by_text("Nincs találat.", exact=False)).to_be_visible()
        p.get_by_label("Keresett érték").fill("szintetikus termék")
        p.get_by_role("button", name="Keresés és rendezés").click()
        expect(p.get_by_role("row")).to_have_count(26)
        screen(p)
        p.screenshot(path=output / f"szamlakereses-{width}.png", full_page=True)

        a.goto(base + ARCHIVE)
        upload(a, [("admin.xlsx", archive_a)])
        admin_id = a.locator("input[name=ids]").first.get_attribute("value")
        imported(a, [admin_id])
        a.goto(base + INVOICES)
        expect(a.get_by_role("link", name=NUMBER, exact=True)).to_be_visible()
        admin_invoice = a.get_by_role("link", name=NUMBER, exact=True).get_attribute("href")
        a.goto(base + PARTNERS)
        admin_partner = a.get_by_role("link", name=SENTINEL).get_attribute("href")
        p.goto(base + ARCHIVE)
        expect(p.get_by_text("admin.xlsx")).to_have_count(0)
        for path in (ARCHIVE + f"{admin_id}/letoltes/", admin_invoice, admin_partner):
            assert request(p, base, path).status == 404
        for path in (ARCHIVE + f"{admin_id}/torles/", admin_invoice + "torles/", admin_partner + "torles/",
                     admin_partner):
            assert request(p, base, path, "POST", {"confirm": "on"}).status == 404
        assert request(p, base, ARCHIVE + "import/", "POST", {"ids": [extra_id, admin_id]}).status == 404
        assert request(a, base, detail_path).status == 404
        screen(a)
    finally:
        for context in (guest, empty, own, other):
            context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        print(f"Chromium {browser.version} · Python {sys.version.split()[0]}", flush=True)
        for width in (360, 1280):
            with tempfile.TemporaryDirectory(prefix="mair005-browser-") as tmp:
                private = Path(tmp)
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", 0))
                    port = sock.getsockname()[1]
                env = os.environ | {
                    "MAIR_SECRET_KEY": secrets.token_urlsafe(48), "MAIR_SETUP_CODE": secrets.token_urlsafe(24),
                    "MAIR_DB_PATH": str(private / "browser.sqlite3"), "MAIR_MAIL_PATH": str(private / "mail"),
                    "MAIR_LOG_PATH": str(private / "errors.jsonl"), "PYTHONUNBUFFERED": "1",
                }
                for commands in (
                    ["migrate", "--noinput", "--verbosity", "0"],
                    ["shell", "--verbosity", "0", "-c",
                     "from gazda.tests.test_mair005 import account; "
                     "account('admin', 'admin'); account('gazda'); account('profil-nelkul', profile=False)"],
                ):
                    subprocess.run([sys.executable, "manage.py", *commands], cwd=ROOT, env=env, check=True)
                with (private / "server.log").open("w+") as log:
                    server = start(env, port, log)
                    try:
                        scenario(browser, width, f"http://127.0.0.1:{port}", args.output)
                    finally:
                        stop(server)
                assert not (private / "mail").exists()
                for path in (private / "errors.jsonl", private / "server.log"):
                    contents = path.read_text()
                    assert SENTINEL not in contents and "nem+szerepel" not in contents
                print(f"{width} px: jogosultság, archívum, import, lista, partner, fókusz és naplószűrés: megfelelt",
                      flush=True)
        browser.close()


if __name__ == "__main__":
    main()
