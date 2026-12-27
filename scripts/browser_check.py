"""Full local synthetic journey; uses two fresh SQLite databases and Chromium contexts."""

import argparse
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.request import build_opener, ProxyHandler, Request

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SETUP, LOGIN, PROFILE, USERS, LOGOUT = (
    "/regisztracio/", "/belepes/", "/profil/", "/felhasznalok/uj/", "/kilepes/"
)
ADMIN = {"name": "Minta Admin", "email": "admin@example.test", "password": "Synthetic1"}
USER = {"name": "Minta User", "email": "user@example.test", "password": "Synthetic2"}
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


def tab_to(page, target):
    for _ in range(32):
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
    assert page.evaluate("document.documentElement.scrollWidth === window.innerWidth")
    assert page.evaluate("""() => [...document.querySelectorAll('input:not([type=hidden])')]
        .every(field => field.labels.length && field.labels[0].textContent.trim())""")
    if output:
        page.screenshot(path=output, full_page=True, animations="disabled")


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
            "FROM gazda_farmerprofile p JOIN gazda_account a ON a.id=p.owner_id ORDER BY a.role"
        ).fetchall()
        assert len(rows) == 2
        assert db.execute("SELECT COUNT(*) FROM gazda_account").fetchone() == (2,)
        assert db.execute("SELECT singleton FROM gazda_setupreservation").fetchall() == [(1,)]
        for row, expected, account in zip(rows, (A, U), (ADMIN, USER), strict=True):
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
    expect(page.get_by_text(own["family_name"], exact=True)).to_be_visible()
    assert other["family_name"] not in page.content()
    assert other["tax_id"] not in page.content()
    screen(page)
    payload = own | {"csrfmiddlewaretoken": csrf(page)}
    cases = [
        (page.request.get(guessed), 404),
        (page.request.post(guessed, form=payload), 404),
        (page.request.post(target + query, form=payload | {"city": "Átírás"}), 409),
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


def exercise(browser, width, output, db_path, base, setup_code):
    a_ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="hu-HU")
    u_ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="hu-HU")
    admin, user = a_ctx.new_page(), u_ctx.new_page()
    try:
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
        fill(admin, creds | {"setup_code": setup_code})
        keyboard_submit(admin, "Admin fiók létrehozása")
        headed(admin, base + LOGIN, "Belépés")
        assert admin.request.get(base + SETUP).status == 404
        login(admin, base, ADMIN, output / f"{width}-02-login-error.png", wrong=True)
        tab_to(admin, admin.get_by_role("link", name="Felhasználókezelés"))
        admin.keyboard.press("Enter")
        headed(admin, base + USERS, "Új felhasználó")
        fill(admin, USER | {"confirm_password": "Mismatch1"})
        keyboard_submit(admin, "Felhasználó létrehozása")
        expect(admin.get_by_text("A két jelszó nem egyezik.")).to_be_visible()
        screen(admin)
        fill(admin, USER | {"confirm_password": USER["password"]})
        keyboard_submit(admin, "Felhasználó létrehozása")
        expect(admin.get_by_role("status")).to_contain_text("A felhasználó létrejött")
        screen(admin, output / f"{width}-03-user-created.png")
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
        assert user.request.get(base + USERS).status == 403
        assert user.request.post(base + USERS, form={
            "csrfmiddlewaretoken": csrf(user), **USER,
        }).status == 403
        screen(user, output / f"{width}-06-user-empty.png")
        fill(user, U)
        keyboard_submit(user, "Profil mentése")
        expect(user.get_by_text("Mentve", exact=True)).to_be_visible()
        screen(user, output / f"{width}-07-user-profile.png")
        rows = inspect_database(db_path)
        isolation(admin, base, rows[1], U, A)
        isolation(user, base, rows[0], A, U)
        assert inspect_database(db_path) == rows
        for page, data, credentials in ((admin, A, ADMIN), (user, U, USER)):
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
    finally:
        u_ctx.close()
        a_ctx.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium)
        print(f"Chromium {browser.version} · Python {sys.version.split()[0]}", flush=True)
        for width in (360, 1280):
            with tempfile.TemporaryDirectory(prefix="mair-browser-") as tmp:
                db_path = Path(tmp) / "browser.sqlite3"
                with socket.socket() as sock:
                    sock.bind(("127.0.0.1", 0))
                    port = sock.getsockname()[1]
                env = os.environ | {
                    "MAIR_SECRET_KEY": secrets.token_urlsafe(48),
                    "MAIR_SETUP_CODE": secrets.token_urlsafe(24),
                    "MAIR_DB_PATH": str(db_path),
                    "PYTHONUNBUFFERED": "1",
                }
                subprocess.run([sys.executable, "manage.py", "migrate", "--noinput", "--verbosity", "0"],
                               cwd=ROOT, env=env, check=True)
                base = f"http://127.0.0.1:{port}"
                with (args.output / f"{width}-server.log").open("w+") as log:
                    server = start(env, port, log)
                    try:
                        exercise(browser, width, args.output, db_path, base, env["MAIR_SETUP_CODE"])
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
                        page.context.close()
                    finally:
                        stop(server)
                    log.seek(0)
                    contents = log.read()
                    assert "Starting development server" in contents
                    for value in (env["MAIR_SETUP_CODE"], env["MAIR_SECRET_KEY"], A["tax_id"], U["tax_id"],
                                  ADMIN["password"], USER["password"], "?id=", "WrongSyntheticCode"):
                        assert value not in contents
                print(f"{width}px PASS — full journey, two contexts, bidirectional isolation, "
                      "DB/hash checks, server restart, log check, keyboard and layout", flush=True)
        browser.close()


if __name__ == "__main__":
    main()
