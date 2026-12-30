"""Full local synthetic journey; uses two fresh SQLite databases and Chromium contexts."""

import argparse
import json
import re
from email import policy
from email.parser import BytesParser
import os
from pathlib import Path
import shutil
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import traceback
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler, Request

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
# A futó alkalmazás egyetlen verzióforrásának olvasása (nincs Django inicializálás).
VERSION = re.search(r'^MAIR_VERSION = "([^"]+)"', (ROOT / "mair/settings.py").read_text(), re.M)[1]
ACCOUNTS = "/felhasznalok/"
SETUP, LOGIN, PROFILE, USERS, LOGOUT = (
    "/regisztracio/", "/belepes/", "/profil/", "/felhasznalok/uj/", "/kilepes/"
)
CONFIG = "/adminisztracio/konfiguracio/"
REGISTER = "/belepes/regisztracio/"
REGISTRATION_NOTICE = "Ha a címre indítható regisztráció, a jelszóbeállító linket levélben küldtük el."
CONFIG_LABEL = "Jelszóbeállító link érvényessége (óra)"
INVITE_DATA = {"name": "Minta User", "email": "user@example.test"}
ADMIN = {"name": "Minta Admin", "email": "admin@example.test", "password": "Synthetic1"}
USER = {"name": "Minta User", "email": "user@example.test", "password": "Synthetic2"}
SELF = {"name": "Minta Önálló", "email": "vendeg@example.test", "password": "Synthetic3"}
A = {
    "family_name": "Minta-Admin", "given_name": "Áron", "taxpayer_id": "01234567",
    "vat_code": "1", "county_code": "01", "country_code": "HU", "postal_code": "A-1",
    "city": "Próbahely", "address": "Szintetikus A út 1.", "tax_id": "0012345678",
}
U = {
    "family_name": "Minta-User", "given_name": "Éva", "taxpayer_id": "09876543",
    "vat_code": "5", "county_code": "02", "country_code": "AT", "postal_code": "A 1234567Z",
    "city": "Mintahely", "address": "Szintetikus U út 2.", "tax_id": "0098765432",
}


S = U | {"family_name": "Minta-Önálló", "tax_id": "0024681357"}

INITIAL_OPTIONALS = {
    "site_country_code": "HU", "site_postal_code": "B-2", "site_city": "Mintatelep",
    "site_address": "Próba út 2.", "address_card_number": "00000123",
    "statistical_number": "00011", "farmer_registry_number": "00012",
    "personal_number": "00013", "health_insurance_number": "00014",
    "identity_card_number": "00015", "driving_licence_number": "00016",
    "chamber_id": "00017", "farmer_decision_number": "00018",
    "mvh_nebih_client_id": "00019", "felir_id": "00020",
    "producer_card_number": "00021", "nebih_activity_id": "00022",
}
INITIAL_BANKS = ("00000000-00000007", "HU00abc12345679")


def tab_to(page, target):
    for _ in range(85):
        if target.evaluate("(element) => element === document.activeElement"):
            return
        page.keyboard.press("Tab")
    raise AssertionError(f"Tab order did not reach {target}")


def fill(page, values):
    for name, value in values.items():
        tab_to(page, page.locator(f'input[name="{name}"]'))
        page.keyboard.press("Control+A")
        page.keyboard.insert_text(value)


def headed(page, url, title):
    expect(page).to_have_url(url)
    expect(page.get_by_role("heading", level=1)).to_have_text(title)


def screen(page, output=None):
    assert page.locator("html").get_attribute("lang") == "hu"
    expect(page.locator("footer").get_by_text(VERSION, exact=True)).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
    assert page.evaluate("""() => [...document.querySelectorAll('input:not([type=hidden])')]
        .every(field => field.labels.length && field.labels[0].textContent.trim())""")
    if output:
        mask = page.locator("input:not([type=hidden]), dd, .account-row > h2, .account-row > p, .error-id code, .profile-group li")
        page.screenshot(path=output, full_page=True, animations="disabled", mask=[mask], mask_color="#d2d7cc")


def keyboard_submit(page, name):
    button = page.get_by_role("button", name=name, exact=True)
    tab_to(page, button)
    assert button.evaluate("(button) => getComputedStyle(button).outlineWidth") != "0px"
    page.keyboard.press("Enter")


def login(page, base, credentials, output=None, wrong=False):
    page.goto(base + LOGIN)
    headed(page, base + LOGIN, "Belépés")
    screen(page)
    if wrong:
        fill(page, {"email": credentials["email"], "password": "SyntheticWrong1"})
        keyboard_submit(page, "Belépés")
        expect(page.get_by_role("alert")).to_contain_text("e-mail-cím vagy jelszó hibás")
        expect(page.locator('input[name=password]')).to_have_value("")
        assert "SyntheticWrong1" not in page.content()
        screen(page, output)
    fill(page, {"email": credentials["email"], "password": credentials["password"]})
    keyboard_submit(page, "Belépés")
    headed(page, base + PROFILE, "Gazdálkodói profil")
    screen(page)


def csrf(page):
    return page.locator("input[name=csrfmiddlewaretoken]").first.input_value()


def logout(page, base):
    assert page.request.get(base + LOGOUT).status == 405
    keyboard_submit(page, "Kijelentkezés")
    headed(page, base + LOGIN, "Belépés")
    screen(page)


def inspect_database(path):
    with sqlite3.connect(path) as db:
        columns = ", ".join(f"p.{name}" for name in A)
        rows = db.execute(
            f"SELECT p.id, a.id, a.role, a.email, a.password, {columns} "
            "FROM gazda_farmerprofile p JOIN gazda_account a ON a.id=p.owner_id ORDER BY a.role, a.email"
        ).fetchall()
        assert len(rows) == 3
        assert db.execute("SELECT COUNT(*) FROM gazda_account").fetchone() == (3,)
        assert db.execute("SELECT COUNT(*) FROM gazda_invitation").fetchone() == (0,)
        assert db.execute("SELECT singleton FROM gazda_setupreservation").fetchall() == [(1,)]
        for row, expected, account in zip(rows, (A, U, S), (ADMIN, USER, SELF), strict=True):
            assert row[3] == account["email"]
            assert row[4].startswith("pbkdf2_sha256$") and account["password"] not in row[4]
            assert dict(zip(A, row[5:], strict=True)) == expected
        return rows


def isolation(page, base, foreign_row, other, own):
    foreign_id, foreign_owner = foreign_row[:2]
    query = f"?id={foreign_id}&owner_id={foreign_owner}"
    guessed = base + PROFILE + f"{foreign_id}/"
    target = base + PROFILE
    page.goto(target + query)
    expect(page.get_by_role("heading", level=1)).to_have_text("Érvénytelen kérés")
    assert other["family_name"] not in page.content()
    assert other["tax_id"] not in page.content()
    screen(page)
    page.goto(target)
    expect(page.get_by_text(own["family_name"], exact=True)).to_be_visible()
    payload = own | {"csrfmiddlewaretoken": csrf(page)}
    cases = [
        (page.request.get(guessed), 404),
        (page.request.post(guessed, form=payload), 404),
        (page.request.post(target + query, form=payload | {"city": "Átírás"}), 400),
        (page.request.post(target, form=payload | {"owner_id": foreign_owner}), 400),
        (page.request.post(target, form=payload | {"role": "admin"}), 400),
    ]
    for response, code in cases:
        assert response.status == code, (response.status, code)
        assert other["family_name"] not in response.text() and other["tax_id"] not in response.text()
    assert "no-store" in page.request.get(target).headers["cache-control"]


def start(env, port, log):
    command = [sys.executable, "manage.py", "runserver", f"127.0.0.1:{port}", "--noreload", "--insecure"]
    process = subprocess.Popen(command, env=env, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}/"
    opener = build_opener(ProxyHandler({}))
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("The Django server exited during startup.")
            try:
                with opener.open(Request(url), timeout=0.25):
                    return process
            except OSError:
                time.sleep(0.1)
        raise TimeoutError("Django did not start.")
    except BaseException:
        stop(process)
        raise


def stop(process):
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def redeem(context, base, mail_path, credentials, output, label, expected_count):
    try:
        paths = list(mail_path.iterdir())
        assert len(paths) == expected_count and mail_path.stat().st_mode & 0o777 == 0o700
        messages = [BytesParser(policy=policy.default).parsebytes(path.read_bytes()) for path in paths]
        [message] = [message for message in messages if str(message["To"]) == credentials["email"]]
        body = message.get_body().get_content()
        links = [line.strip() for line in body.splitlines() if line.startswith("http")]
        assert len(links) == 1 and credentials["password"] not in body
        link = links[0]
        uri = urlsplit(link)
        assert (uri.scheme, uri.netloc, uri.query, uri.fragment) == ("http", urlsplit(base).netloc, "", "")
        assert uri.path.startswith("/meghivas/")

        page = context.new_page()
        response = page.goto(link)
        assert response.status == 200 and response.headers["referrer-policy"] == "no-referrer"
        assert "no-store" in response.headers["cache-control"]
        expect(page.get_by_role("heading", level=1)).to_have_text("Első jelszó beállítása")
        screen(page, output / f"{label}-elso-jelszo.png")
        assert page.request.get(link).status == 200
        assert page.request.post(link, form={}).status == 403
        fill(page, {"password": credentials["password"], "confirm_password": "Mismatch1"})
        keyboard_submit(page, "Jelszó beállítása")
        expect(page.get_by_text("A két jelszó nem egyezik.")).to_be_visible()
        expect(page.locator('input[name=password]')).to_have_value("")
        assert uri.path not in page.content()
        screen(page)
        fill(page, {"password": credentials["password"], "confirm_password": credentials["password"]})
        with page.expect_response(lambda result: result.request.method == "POST" and result.url == link) as saved:
            keyboard_submit(page, "Jelszó beállítása")
        assert saved.value.status == 302 and saved.value.headers["location"] == "/"
        headed(page, base + PROFILE, "Gazdálkodói profil")
        expect(page.get_by_role("button", name="Profil mentése")).to_be_visible()
        assert page.request.get(base + "/", max_redirects=0).headers["location"] == PROFILE
        screen(page)
        logout(page, base)
        assert page.request.get(base + PROFILE, max_redirects=0).headers["location"] == LOGIN
        invalid = page.request.get(link)
        replay = page.request.post(link, form={"csrfmiddlewaretoken": csrf(page)})
        tampered = page.request.get(link[:-1] + "x/")
        assert invalid.status == replay.status == tampered.status == 400
        assert len({safe_error(result) for result in (invalid, replay, tampered)}) == 1
        assert "A meghívó nem érvényes" in invalid.text() and credentials["email"] not in invalid.text()
        login(page, base, credentials)
        expect(page.get_by_role("button", name="Profil mentése")).to_be_visible()
        return uri.path, page
    except Exception as exc:
        # Playwright exceptions can include the navigation URL. Do not retain or print it.
        failed_line = traceback.extract_tb(exc.__traceback__)[0].lineno
        raise RuntimeError(
            f"A meghívó böngészőpróbája sikertelen (ellenőrzés sora: {failed_line}); nincs nyers kérésút."
        ) from None


def keyboard_link(page, name):
    link = page.get_by_role("link", name=name, exact=True)
    tab_to(page, link)
    expect(link).to_be_focused()
    assert link.evaluate("(link) => getComputedStyle(link).outlineWidth") == "3px"
    page.keyboard.press("Enter")


def register(page, base, output, width):
    page.goto(base + LOGIN)
    keyboard_link(page, "Regisztráció")
    headed(page, base + REGISTER, "Regisztráció")
    screen(page, output / f"{width}-vendeg-regisztracio.png")
    assert page.locator("main input:not([type=hidden])").count() == 2
    keyboard_link(page, "Vissza a belépéshez")
    headed(page, base + LOGIN, "Belépés")
    keyboard_link(page, "Regisztráció")
    for data in ({}, {"name": "a" * 151, "email": "nem-email"}):
        page.locator("main form").evaluate("(form) => form.noValidate = true")
        page.locator("#id_name").evaluate("(field) => field.removeAttribute('maxlength')")
        fill(page, data)
        keyboard_submit(page, "Regisztráció indítása")
        headed(page, base + REGISTER, "Regisztráció")
        for field in ("name", "email"):
            expect(page.locator(f"#id_{field}_error")).to_be_visible()
            expect(page.locator(f"#id_{field}")).to_have_attribute("aria-invalid", "true")
        screen(page)
    screen(page, output / f"{width}-vendeg-regisztracio-hiba.png")


def exercise(browser, width, output, db_path, mail_path, base, setup_code):
    a_ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="hu-HU")
    u_ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="hu-HU")
    s_ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="hu-HU")
    admin, user, guest = a_ctx.new_page(), u_ctx.new_page(), s_ctx.new_page()
    try:
        for route in (LOGIN, REGISTER, "/meghivas/teszt/"):
            response = guest.request.get(base + route, max_redirects=0)
            assert response.status == 302 and response.headers["location"] == SETUP
        admin.goto(base + "/")
        headed(admin, base + SETUP, "Első Admin fiók")
        screen(admin, output / f"{width}-01-setup.png")
        admin.keyboard.press("Tab")
        assert admin.evaluate("document.activeElement.textContent.trim()") == "Ugrás a tartalomra"
        admin.keyboard.press("Enter")
        assert admin.evaluate("document.activeElement.id") == "tartalom"
        admin.keyboard.press("Tab")
        expect(admin.get_by_label("Telepítői kód")).to_be_focused()
        assert admin.get_by_label("Telepítői kód").evaluate(
            "(field) => getComputedStyle(field).outlineWidth"
        ) == "3px"
        creds = ADMIN | {"confirm_password": ADMIN["password"]}
        fill(admin, creds | {"setup_code": "WrongSyntheticCode"})
        keyboard_submit(admin, "Admin fiók létrehozása")
        expect(admin.get_by_text("A telepítői kód hibás.")).to_be_visible()
        expect(admin.get_by_label("Telepítői kód")).to_have_value("")
        assert "WrongSyntheticCode" not in admin.content() and ADMIN["password"] not in admin.content()
        screen(admin)
        with sqlite3.connect(db_path) as db:
            assert db.execute("SELECT COUNT(*) FROM gazda_account").fetchone() == (0,)
        fill(admin, creds | {"setup_code": setup_code})
        keyboard_submit(admin, "Admin fiók létrehozása")
        headed(admin, base + LOGIN, "Belépés")
        assert admin.request.get(base + SETUP).status == 404
        with sqlite3.connect(db_path) as db:
            assert db.execute("SELECT role FROM gazda_account").fetchall() == [("admin",)]
        login(admin, base, ADMIN, output / f"{width}-02-login-error.png", wrong=True)
        assert not mail_path.exists()
        user.goto(base + LOGIN)
        for route in (PROFILE, USERS, CONFIG):
            assert user.request.get(base + route, max_redirects=0).headers["location"] == LOGIN
            assert user.request.post(base + route, max_redirects=0, form={}).headers["location"] == LOGIN
        expect(user.get_by_role("group", name="Adminisztráció")).to_have_count(0)
        tab_to(admin, admin.get_by_role("link", name="Konfiguráció"))
        admin.keyboard.press("Enter")
        headed(admin, base + CONFIG, "Konfiguráció")
        expect(admin.get_by_label(CONFIG_LABEL)).to_have_value("24")
        assert admin.request.post(base + CONFIG, form={"invite_hours": "1"}).status == 403
        fill(admin, {"invite_hours": ""})
        # Empty required fields are normally blocked by Chromium; submit once
        # without native validation to verify server rendering and focus order.
        admin.locator("main form").evaluate("(form) => form.noValidate = true")
        keyboard_submit(admin, "Konfiguráció mentése")
        expect(admin.locator("#id_invite_hours_error")).to_be_visible()
        screen(admin, output / f"{width}-03-configuration-error.png")
        fill(admin, {"invite_hours": "1"})
        keyboard_submit(admin, "Konfiguráció mentése")
        headed(admin, base + CONFIG, "Konfiguráció")
        expect(admin.get_by_label(CONFIG_LABEL)).to_have_value("1")
        screen(admin, output / f"{width}-03-configuration.png")

        tab_to(admin, admin.get_by_role("link", name="Felhasználókezelés"))
        admin.keyboard.press("Enter")
        headed(admin, base + ACCOUNTS, "Felhasználókezelés")
        keyboard_link(admin, "Új felhasználó meghívása")
        headed(admin, base + USERS, "Új felhasználó meghívása")
        assert admin.locator('main input:not([type=hidden])').count() == 2
        fill(admin, INVITE_DATA)
        keyboard_submit(admin, "Meghívó kiadása")
        expect(admin.get_by_role("status")).to_contain_text("helyi levélbefogóba került")
        screen(admin, output / f"{width}-03-invitation-captured.png")
        fill(admin, INVITE_DATA)
        keyboard_submit(admin, "Meghívó kiadása")
        expect(admin.get_by_text("már van érvényes meghívó", exact=False)).to_be_visible()
        screen(admin)
        with sqlite3.connect(db_path) as db:
            assert db.execute("SELECT COUNT(*) FROM gazda_account").fetchone() == (1,)
            assert db.execute("SELECT email, invite_hours FROM gazda_invitation").fetchall() == [(USER["email"], 1)]
        register(guest, base, output, width)
        assert len(list(mail_path.iterdir())) == 1
        with sqlite3.connect(db_path) as db:
            assert db.execute("SELECT COUNT(*) FROM gazda_account").fetchone() == (1,)
            assert db.execute("SELECT COUNT(*) FROM gazda_invitation").fetchone() == (1,)
        # Admin indított először: a Vendég ugyanazt a nyugtát kapja, új fájl nélkül.
        notices = []
        for credentials in (USER, SELF):
            fill(guest, {"name": SELF["name"], "email": credentials["email"].upper()})
            keyboard_submit(guest, "Regisztráció indítása")
            headed(guest, base + LOGIN, "Belépés")
            notices.append(guest.get_by_role("status").inner_text())
            screen(guest)
            guest.reload()
            expect(guest.get_by_role("status")).to_have_count(0)
            if credentials is USER:
                assert len(list(mail_path.iterdir())) == 1
                guest.goto(base + REGISTER)
        assert notices == [REGISTRATION_NOTICE, REGISTRATION_NOTICE]
        with browser.new_context(viewport={"width": width, "height": 900}, locale="hu-HU") as recipient:
            admin_path, _ = redeem(recipient, base, mail_path, USER, output, f"{width}-meghivo", 2)
        with browser.new_context(viewport={"width": width, "height": 900}, locale="hu-HU") as recipient:
            guest_path, self_user = redeem(recipient, base, mail_path, SELF, output, f"{width}-vendeg", 2)
            fill(self_user, S | INITIAL_OPTIONALS)
            self_user.locator("#id_bank-0-number").fill(INITIAL_BANKS[0])
            self_user.get_by_role("button", name="Bankszámlasor hozzáadása").click()
            self_user.locator("#id_bank-1-number").fill(INITIAL_BANKS[1])
            keyboard_submit(self_user, "Profil mentése")
            expect(self_user.get_by_text("Mentve", exact=True)).to_be_visible()
            self_user.reload()
            for value in (*INITIAL_OPTIONALS.values(), *INITIAL_BANKS):
                expect(self_user.get_by_text(value, exact=True)).to_be_visible()
            expect(self_user.get_by_text(S["family_name"], exact=True)).to_be_visible()
            logout(self_user, base)
        tab_to(admin, admin.get_by_role("link", name="Gazdálkodói profil"))
        admin.keyboard.press("Enter")
        headed(admin, base + PROFILE, "Gazdálkodói profil")
        expect(admin.get_by_role("button", name="Profil mentése")).to_be_visible()
        fill(admin, A | {"vat_code": "0"})
        keyboard_submit(admin, "Profil mentése")
        expect(admin.get_by_text("Egy számjegy 1 és 5 között.", exact=True).last).to_be_visible()
        expect(admin.get_by_label("ÁFA-kód")).to_have_attribute("aria-invalid", "true")
        screen(admin, output / f"{width}-04-profile-error.png")
        fill(admin, A)
        keyboard_submit(admin, "Profil mentése")
        expect(admin.get_by_text("Mentve", exact=True)).to_be_visible()
        screen(admin, output / f"{width}-05-admin-profile.png")
        login(user, base, USER)
        expect(user.get_by_label("Vezetéknév")).to_have_value("")
        expect(user.get_by_label("Adóazonosító jel")).to_have_value("")
        assert A["family_name"] not in user.content() and A["tax_id"] not in user.content()
        expect(user.get_by_role("link", name="Felhasználókezelés")).to_have_count(0)
        expect(user.get_by_role("link", name="Konfiguráció")).to_have_count(0)
        for route, data in ((USERS, INVITE_DATA), (CONFIG, {"invite_hours": "2"})):
            assert user.request.get(base + route).status == 403
            assert user.request.post(base + route, form=data | {"csrfmiddlewaretoken": csrf(user)}).status == 403
        screen(user, output / f"{width}-06-user-empty.png")
        fill(user, U)
        keyboard_submit(user, "Profil mentése")
        expect(user.get_by_text("Mentve", exact=True)).to_be_visible()
        screen(user, output / f"{width}-07-user-profile.png")
        rows = inspect_database(db_path)
        isolation(admin, base, rows[1], U, A)
        isolation(user, base, rows[0], A, U)
        login(guest, base, SELF)
        isolation(guest, base, rows[1], U, S)
        isolation(user, base, rows[2], S, U)
        assert inspect_database(db_path) == rows
        for page, data, credentials in ((admin, A, ADMIN), (user, U, USER), (guest, S, SELF)):
            old_session = next(cookie["value"] for cookie in page.context.cookies() if cookie["name"] == "sessionid")
            logout(page, base)
            response = page.request.get(base + PROFILE, headers={"Cookie": f"sessionid={old_session}"},
                                        max_redirects=0)
            assert response.status == 302 and response.headers["location"] == LOGIN
            login(page, base, credentials)
            expect(page.get_by_text(data["family_name"], exact=True)).to_be_visible()
            expect(page.get_by_text(data["tax_id"], exact=True)).to_be_visible()
            logout(page, base)
        assert inspect_database(db_path) == rows
        extra = lifecycle(admin, user, guest, base, db_path, mail_path, width, output)
        return admin_path, guest_path, *extra
    finally:
        s_ctx.close()
        u_ctx.close()
        a_ctx.close()


def safe_error(response):
    identifier = response.headers["x-error-id"]
    assert re.fullmatch(r"[a-f0-9-]{36}", identifier) and response.text().count(identifier) == 1
    return response.text().replace(identifier, "[hibaazonosító]")


def verify_error(page, response, log, status):
    assert response.status == status
    identifier = response.headers["x-error-id"]
    expect(page.locator(".error-id code")).to_have_text(identifier)
    assert any(item["id"] == identifier for item in map(json.loads, log.read_text().splitlines()))


def last_link(mail_path, subject, email):
    messages = [BytesParser(policy=policy.default).parsebytes(path.read_bytes()) for path in mail_path.iterdir()]
    [message] = [message for message in messages if str(message["Subject"]) == subject and str(message["To"]) == email]
    [link] = [line for line in message.get_body().get_content().splitlines() if line.startswith("http")]
    return link


def protocol_error(base, errors):
    # A HTTP-kiszolgáló által, az alkalmazás előtt elutasított kérés.
    marker = "mair-szintetikus-protokollproba"
    url = urlsplit(base)
    with socket.create_connection((url.hostname, url.port), timeout=5) as conn:
        conn.sendall(f"GET /{marker} HTTP/1.1 EXTRA\r\n\r\n".encode())
        data = conn.makefile("rb").read()
    assert marker.encode() not in data
    identifier = re.search(rb"(?im)^X-Error-ID: ([0-9a-f-]{36})", data)[1].decode()
    assert any(item["id"] == identifier and item["ok"] == "http_protokoll"
               for item in map(json.loads, errors.read_text().splitlines()))


def lifecycle(admin, user, guest, base, db, mail_path, width, output):
    """Új fiókéletciklus és profil, a korábbi utak végigjárása után."""
    paths = []
    errors = mail_path.parent / "errors.jsonl"
    try:
        protocol_error(base, errors)
        # A formában és a 404-en ugyanaz az ID jelenik meg, mint a helyi naplóban.
        response = guest.goto(base + "/nem-letezik/")
        verify_error(guest, response, errors, 404)
        screen(guest)
        assert not guest.locator("nav").get_by_text("Adminisztráció").count()
        login(admin, base, ADMIN)
        login(user, base, USER)
        user.get_by_role("link", name="Szerkesztés").click()
        expect(user.get_by_label("Vezetéknév")).to_have_value(U["family_name"])
        user.get_by_label("Felír azonosító").fill("000471")
        user.get_by_label("Telephely országkódja").fill("HU")
        user.get_by_label("Vezetéknév").fill("Nem mentett")
        keyboard_link(user, "Mégse")
        expect(user.get_by_text(U["family_name"], exact=True)).to_be_visible()
        user.get_by_role("link", name="Szerkesztés").click()
        user.get_by_label("Felír azonosító").fill("000471")
        user.get_by_label("Telephely országkódja").fill("HU")
        user.locator("#id_bank-0-number").fill("00000000-00000001")
        add = user.get_by_role("button", name="Bankszámlasor hozzáadása")
        tab_to(user, add)
        user.keyboard.press("Enter")
        expect(user.locator("#id_bank-1-number")).to_be_focused()
        user.locator("#id_bank-1-number").fill("INVALID")
        with user.expect_response(lambda result: result.request.method == "POST" and result.url.endswith(PROFILE)) as failed:
            keyboard_submit(user, "Profil mentése")
        verify_error(user, failed.value, errors, 200)
        expect(user.locator("#id_bank-1-number_error")).to_be_visible()
        expect(user.locator("#id_bank-0-number")).to_have_value("00000000-00000001")
        user.locator("#id_bank-1-number").fill("HU00abc12345678")
        keyboard_submit(user, "Profil mentése")
        expect(user.get_by_text("HU00abc12345678", exact=True)).to_be_visible()
        screen(user, output / f"{width}-mair004-sajat-profil.png")
        user.get_by_role("link", name="Szerkesztés").click()
        user.get_by_label("Felír azonosító").fill("")
        hosszú_számlaszám = "HU12" + 30 * "W"
        user.locator("#id_bank-0-number").fill(hosszú_számlaszám)
        user.locator("#id_bank-1-DELETE").check()
        keyboard_submit(user, "Profil mentése")
        number = user.locator(".bank-numbers").get_by_text(hosszú_számlaszám, exact=True)
        expect(number).to_be_visible()
        assert number.evaluate("""element => element.scrollWidth <= element.clientWidth""")
        screen(user, output / f"{width}-mair004-hosszu-szamlaszam.png")
        expect(user.get_by_text("000471", exact=True)).to_have_count(0)
        expect(user.get_by_text("HU00abc12345678", exact=True)).to_have_count(0)
        assert user.request.get(base + ACCOUNTS).status == 403
        keyboard_link(admin, "Felhasználókezelés")
        expect(admin.locator('a[aria-current="page"]')).to_have_text("Felhasználókezelés")
        assert admin.get_by_role("group", name="Felhasználói fiók").count() == 1
        admin.get_by_label("Fiókállapot").select_option("inaktiv")
        keyboard_submit(admin, "Szűrés")
        expect(admin.get_by_text("Nincs a szűrésnek megfelelő fiók.")).to_be_visible()
        admin.get_by_label("Fiókállapot").select_option("mind")
        keyboard_submit(admin, "Szűrés")
        screen(admin, output / f"{width}-mair004-fioklista.png")
        row = admin.get_by_role("article", name=USER["email"])
        row.get_by_label("Új szerep").select_option("admin")
        row.get_by_role("button", name="Szerep mentése").click()
        assert user.request.get(base + ACCOUNTS).status == 200
        row.get_by_label("Új szerep").select_option("user")
        row.get_by_role("button", name="Szerep mentése").click()
        assert user.request.get(base + ACCOUNTS).status == 403
        session = next(item["value"] for item in user.context.cookies() if item["name"] == "sessionid")
        row.get_by_role("button", name="Inaktiválás").click()
        expect(row.get_by_text("Inaktív", exact=False).first).to_be_visible()
        assert user.request.get(base + PROFILE, max_redirects=0).headers["location"] == LOGIN
        row.get_by_role("button", name="Reaktiválás indítása").click()
        link = last_link(mail_path, "MAIR – fiókreaktiválás", USER["email"])
        paths.append(urlsplit(link).path)
        with sqlite3.connect(db) as connection:
            [before] = connection.execute("SELECT id,name,role,is_active FROM gazda_account WHERE email=?", (USER["email"],))
        user.goto(link)
        with sqlite3.connect(db) as connection:
            assert connection.execute("SELECT is_active FROM gazda_account WHERE id=?", (before[0],)).fetchone() == (0,)
        fill(user, {"password": USER["password"], "confirm_password": USER["password"]})
        keyboard_submit(user, "Jelszó beállítása")
        headed(user, base + PROFILE, "Gazdálkodói profil")
        expect(user.get_by_text(U["family_name"], exact=True)).to_be_visible()
        with sqlite3.connect(db) as connection:
            assert connection.execute("SELECT id,name,role,is_active FROM gazda_account WHERE id=?", (before[0],)).fetchone() == (*before[:3], 1)
        assert guest.request.get(base + PROFILE, headers={"Cookie": f"sessionid={session}"},
                                 max_redirects=0).headers["location"] == LOGIN
        admin.reload()
        row.get_by_role("button", name="Jelszó-visszaállítás").click()
        reset = last_link(mail_path, "MAIR – jelszó-visszaállítás", USER["email"])
        paths.append(urlsplit(reset).path)
        logout(user, base)
        login(user, base, USER)
        logout(user, base)
        user.goto(reset)
        updated = USER | {"password": "SyntheticReset4"}
        fill(user, {"password": updated["password"], "confirm_password": updated["password"]})
        keyboard_submit(user, "Jelszó beállítása")
        headed(user, base + LOGIN, "Belépés")
        login(user, base, updated)
        # A másik meglévő fiók a nyilvános regisztrációból tér vissza.
        self_row = admin.get_by_role("article", name=SELF["email"])
        self_row.get_by_role("button", name="Inaktiválás").click()
        guest.goto(base + REGISTER)
        fill(guest, {"name": "Ezt nem mentjük", "email": SELF["email"]})
        keyboard_submit(guest, "Regisztráció indítása")
        headed(guest, base + LOGIN, "Belépés")
        guest_link = last_link(mail_path, "MAIR – fiókreaktiválás", SELF["email"])
        paths.append(urlsplit(guest_link).path)
        guest.goto(guest_link)
        with sqlite3.connect(db) as connection:
            assert connection.execute("SELECT is_active FROM gazda_account WHERE email=?", (SELF["email"],)).fetchone() == (0,)
        fill(guest, {"password": SELF["password"], "confirm_password": SELF["password"]})
        keyboard_submit(guest, "Jelszó beállítása")
        headed(guest, base + PROFILE, "Gazdálkodói profil")
        expect(guest.get_by_text(S["family_name"], exact=True)).to_be_visible()
        row.get_by_role("link", name="Végleges törlés").click()
        expect(admin.get_by_role("heading", level=1)).to_have_text("Fiók végleges törlése")
        screen(admin, output / f"{width}-mair004-torles.png")
        keyboard_link(admin, "Mégse")
        expect(row).to_be_visible()
        row.get_by_role("link", name="Végleges törlés").click()
        admin.get_by_label("A törlendő fiók pontos e-mail-címe").fill(USER["email"])
        keyboard_submit(admin, "Véglegesen törlöm")
        expect(row).to_have_count(0)
        assert user.request.get(base + PROFILE, max_redirects=0).headers["location"] == LOGIN
        with sqlite3.connect(db) as connection:
            assert connection.execute("SELECT COUNT(*) FROM gazda_farmerprofile").fetchone() == (2,)
            assert connection.execute("SELECT number FROM gazda_bankaccount ORDER BY position").fetchall() == [(number,) for number in INITIAL_BANKS]
        return paths
    except Exception as exc:
        line = traceback.extract_tb(exc.__traceback__)[0].lineno
        raise RuntimeError(f"MAIR-004 böngészőpróba: sikertelen ellenőrzés a(z) {line}. sorban.") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", default=shutil.which("chromium"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.chromium:
        parser.error("adja meg a helyi Chromium futtatható fájlját: --chromium")
    if args.output is None:
        args.output = Path(tempfile.mkdtemp(prefix="mair-browser-evidence-"))
    print(f"Evidence: {args.output}", flush=True)
    args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        print(f"Chromium {browser.version} · Python {sys.version.split()[0]}", flush=True)
        for width in (360, 1280):
            with tempfile.TemporaryDirectory(prefix="mair-browser-") as tmp:
                db_path = Path(tmp) / "browser.sqlite3"
                mail_path = Path(tmp) / "capture"
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", 0))
                    port = sock.getsockname()[1]
                env = os.environ | {
                    "MAIR_SECRET_KEY": secrets.token_urlsafe(48),
                    "MAIR_SETUP_CODE": secrets.token_urlsafe(24),
                    "MAIR_DB_PATH": str(db_path),
                    "MAIR_MAIL_PATH": str(mail_path),
                    "MAIR_LOG_PATH": str(Path(tmp) / "errors.jsonl"),
                    "PYTHONUNBUFFERED": "1",
                }
                subprocess.run([sys.executable, "manage.py", "migrate", "--noinput", "--verbosity", "0"],
                               cwd=ROOT, env=env, check=True)
                base = f"http://127.0.0.1:{port}"
                with (Path(tmp) / "server.log").open("w+") as log:
                    server = start(env, port, log)
                    try:
                        private_paths = exercise(
                            browser, width, args.output, db_path, mail_path, base, env["MAIR_SETUP_CODE"]
                        )
                    finally:
                        stop(server)
                    restarted = env.copy()
                    del restarted["MAIR_SETUP_CODE"]
                    server = start(restarted, port, log)
                    try:
                        page = browser.new_page(viewport={"width": width, "height": 900})
                        assert page.request.get(base + SETUP).status == 404
                        assert page.request.post(base + SETUP, form={}).status == 404
                        login(page, base, ADMIN)
                        expect(page.get_by_text(A["family_name"], exact=True)).to_be_visible()
                        page.goto(base + CONFIG)
                        expect(page.get_by_label(CONFIG_LABEL)).to_have_value("1")
                        screen(page)
                        page.context.close()
                    finally:
                        stop(server)
                    log.seek(0)
                    contents = log.read()
                    errors = Path(env["MAIR_LOG_PATH"]).read_text()
                    assert "Starting development server" in contents
                    assert all(path not in contents and path not in errors for path in private_paths), "Nyers meghívóút a szervernaplóban."
                    for value in (env["MAIR_SETUP_CODE"], env["MAIR_SECRET_KEY"], A["tax_id"], U["tax_id"],
                                  ADMIN["password"], USER["password"], SELF["password"], S["tax_id"], "?id=", "WrongSyntheticCode",
                                  "mair-szintetikus-protokollproba", "SyntheticReset4", *INITIAL_BANKS):
                        assert value not in contents and value not in errors
                print(f"{width}px SIKER — telepítés, vendégűrlap, Admin-meghívás, helyi levél, két azonnali belépés, "
                      "újrabelépés, profilszeparáció, SQLite/jelszókivonat, konfiguráció újraindítás után, "
                      "napló, billentyűzet, tördelés, fiókéletciklus, profilszerkesztés és új hibajelzések", flush=True)
        browser.close()


if __name__ == "__main__":
    main()
