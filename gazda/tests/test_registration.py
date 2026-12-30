from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch
from urllib.parse import urlsplit

from django.contrib.auth import SESSION_KEY
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connection
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from gazda.invitations import issue_invitation
from gazda.mail import PrivateFileBackend
from gazda.models import Account, Configuration, FarmerProfile, Invitation
from gazda.tests.test_invitations import (
    EMAIL, ISSUE_TIME, NEW, PASSWORDS, admin_client, captured_target,
)
from gazda.tests.test_journey import (
    CODE, CONFIGURATION, LOGIN, LOGOUT, NEW_USER, PASSWORD, PROFILE, PROFILE_A, PROFILE_U, SETUP,
    account_data, csrf_post,
)


REGISTER = reverse("register_user")
NOTICE = "Ha a címre indítható regisztráció, a jelszóbeállító linket levélben küldtük el."


class RegistrationGateTest(TestCase):
    @override_settings(MAIR_SETUP_CODE=CODE)
    def test_ac01_setup_precedes_both_guest_forms(self):
        guest = Client(enforce_csrf_checks=True)
        for route in (LOGIN, REGISTER, "/meghivas/teszt/"):
            self.assertRedirects(guest.get(route), SETUP)
        guest.get(SETUP)
        data = account_data()
        self.assertContains(csrf_post(guest, SETUP, data | {"setup_code": "Hibás"}), "A telepítői kód hibás.")
        self.assertFalse(Account.objects.exists())
        self.assertRedirects(csrf_post(guest, SETUP, data | {"setup_code": CODE}), LOGIN)
        self.assertEqual(list(Account.objects.values_list("role", flat=True)), [Account.Role.ADMIN])
        self.assertEqual(guest.get(SETUP).status_code, 404)
        self.assertEqual(guest.get(REGISTER).status_code, 200)


class RegistrationTest(TestCase):
    def setUp(self):
        self.admin = admin_client()
        self.guest = Client(enforce_csrf_checks=True)
        self.guest.get(REGISTER)

    def issue(self, data=NEW, *, client=None, route=REGISTER):
        client = client or self.guest
        response = csrf_post(client, route, data)
        self.assertRedirects(response, LOGIN if route == REGISTER else NEW_USER, fetch_redirect_response=False)
        return captured_target(mail.outbox[-1]).path

    def notice(self, data):
        response = csrf_post(self.guest, REGISTER, data)
        self.assertRedirects(response, LOGIN, fetch_redirect_response=False)
        self.assertContains(self.guest.get(LOGIN), NOTICE, count=1)
        self.assertNotContains(self.guest.get(LOGIN), NOTICE)
        return response

    def snapshot(self):
        return list(Invitation.objects.order_by("email").values())

    def test_ac02_labels_and_server_validation(self):
        self.assertContains(self.guest.get(LOGIN), f'href="{REGISTER}">Regisztráció</a>')
        page = self.guest.get(REGISTER)
        self.assertContains(page, f'href="{LOGIN}">Vissza a belépéshez</a>')
        self.assertEqual(list(page.context["form"].fields), ["name", "email"])
        for data, fields in (
            ({}, {"name", "email"}),
            ({"name": "  ", "email": "hibás"}, {"name", "email"}),
            ({"name": "x" * 151, "email": "a" * 245 + "@example.test"}, {"name", "email"}),
        ):
            with self.subTest(fields=fields):
                response = csrf_post(self.guest, REGISTER, data)
                self.assertContains(response, "Ellenőrizze a megjelölt mezőket.")
                self.assertEqual(set(response.context["form"].errors), fields)
                for field in fields:
                    self.assertContains(response, f'id="id_{field}_error"')
        self.assertEqual(Account.objects.count(), 1)
        self.assertFalse(Invitation.objects.exists())
        self.assertEqual(mail.outbox, [])

    def test_ac03_private_file_port_and_rollback_after_write(self):
        with TemporaryDirectory() as root:
            capture = Path(root) / "mail"
            guest = Client(enforce_csrf_checks=True, HTTP_HOST="127.0.0.1:8675")
            guest.get(REGISTER)
            original = PrivateFileBackend.write_message

            def write_then_fail(backend, message):
                original(backend, message)
                raise OSError("Szimulált írási hiba")

            with override_settings(EMAIL_BACKEND="gazda.mail.PrivateFileBackend", EMAIL_FILE_PATH=capture):
                with patch.object(PrivateFileBackend, "write_message", write_then_fail):
                    failed = csrf_post(guest, REGISTER, NEW)
                self.assertEqual(failed.status_code, 302)
                notice = guest.get(LOGIN)
                self.assertContains(notice, NOTICE)
                self.assertEqual(notice["X-Error-ID"], failed["X-Error-ID"])
                self.assertFalse(Invitation.objects.exists())
                [failed_file] = capture.iterdir()
                stale = self.read_capture(failed_file)[1]
                self.assertEqual(guest.get(stale.path).status_code, 400)
                failed_file.unlink()
                self.assertRedirects(csrf_post(guest, REGISTER, NEW), LOGIN)
                [file] = capture.iterdir()
                self.assertEqual(capture.stat().st_mode & 0o777, 0o700)
                recipient, link = self.read_capture(file)
                self.assertEqual((recipient, link.scheme, link.netloc), (EMAIL, "http", "127.0.0.1:8675"))
                self.assertEqual(guest.get(link.path).status_code, 200)
                self.assertEqual(guest.get(stale.path).status_code, 400)
                self.assertEqual(guest.get(f"/static/{file.name}").status_code, 404)
        row = Invitation.objects.get()
        self.assertEqual((row.name, row.email), ("Minta Címzett", EMAIL))
        self.assertEqual(Account.objects.count(), 1)
        self.assertFalse(FarmerProfile.objects.exists())
        self.assertNotIn(SESSION_KEY, guest.session)

    @staticmethod
    def read_capture(file):
        message = BytesParser(policy=policy.default).parsebytes(file.read_bytes())
        [link] = [line for line in message.get_body().get_content().splitlines() if line.startswith("http")]
        return str(message["To"]), urlsplit(link)

    def test_ac04_occupied_and_both_cross_channel_orders(self):
        Account.objects.create_user("user@example.test", "Eredeti User", PASSWORD, role="user")
        original = list(Account.objects.order_by("email").values("email", "name", "role"))
        for email in (" ADMIN@EXAMPLE.TEST ", " USER@EXAMPLE.TEST "):
            self.notice(NEW | {"email": email})
            self.assertIn("email", csrf_post(self.admin, NEW_USER, NEW | {"email": email}).context["form"].errors)
        self.assertEqual(mail.outbox, [])
        self.assertEqual(self.snapshot(), [])
        self.assertEqual(list(Account.objects.order_by("email").values("email", "name", "role")), original)
        self.notice(NEW)
        guest_link = captured_target(mail.outbox[-1]).path
        admin_link = self.issue(NEW | {"email": "Admin-Indulas@example.test"}, client=self.admin, route=NEW_USER)
        first = self.snapshot()
        self.assertRedirects(csrf_post(self.admin, CONFIGURATION, {"invite_hours": 1}), CONFIGURATION)
        changed = {"name": "Nem írhatja felül", "email": " RECIPIENT@EXAMPLE.TEST "}
        self.notice(changed)
        self.notice(changed)
        self.notice(changed | {"email": " ADMIN-INDULAS@EXAMPLE.TEST "})
        self.assertContains(csrf_post(self.admin, NEW_USER, changed), "már van érvényes meghívó")
        self.assertEqual(self.snapshot(), first)
        self.assertEqual(len(mail.outbox), 2)
        for link in (guest_link, admin_link):
            self.assertEqual(self.guest.get(link).status_code, 200)

    def test_ac05_both_routes_snapshot_and_reissue_boundaries(self):
        cases = []
        with patch("gazda.invitations.timezone.now", return_value=ISSUE_TIME):
            for hours in (24, 1):
                for client, route, label in ((self.admin, NEW_USER, "admin"), (self.guest, REGISTER, "vendeg")):
                    data = NEW | {"email": f"{label}{hours}@example.test"}
                    cases.append((hours, self.issue(data, client=client, route=route), data, client, route))
                self.assertRedirects(csrf_post(self.admin, CONFIGURATION, {"invite_hours": 1}), CONFIGURATION)
        for hours, link, data, client, route in cases:
            self.assertEqual(Invitation.objects.get(email=data["email"]).invite_hours, hours)
            limit = ISSUE_TIME + timedelta(hours=hours)
            for delta, status in ((-1, 200), (0, 400), (1, 400)):
                with patch("gazda.invitations.timezone.now", return_value=limit + timedelta(microseconds=delta)):
                    self.assertEqual(self.guest.get(link).status_code, status)
            with patch("gazda.invitations.timezone.now", return_value=limit):
                fresh = self.issue(data, client=client, route=route)
                self.assertNotEqual(link, fresh)
                self.assertEqual(self.guest.get(link).status_code, 400)
                self.assertEqual(self.guest.get(fresh).status_code, 200)

    def test_ac06_bad_passwords_and_expiry_between_get_and_post(self):
        with patch("gazda.invitations.timezone.now", return_value=ISSUE_TIME):
            target = self.issue()
            for pwd, confirm, field in (
                ("Short1", "Short1", "password"), ("NoNumber", "NoNumber", "password"),
                ("noncapital1", "noncapital1", "password"), (PASSWORD, "NemEgyezik1", "confirm_password"),
            ):
                self.assertEqual(self.guest.get(target).status_code, 200)
                response = csrf_post(self.guest, target, {"password": pwd, "confirm_password": confirm})
                self.assertContains(response, "Ellenőrizze a megjelölt mezőket.")
                self.assertIn(field, response.context["form"].errors)
                self.assertNotContains(response, pwd)
                self.assertNotContains(response, confirm)
                self.assertEqual(Invitation.objects.count(), 1)
            self.assertEqual(self.guest.get(target).status_code, 200)
        with patch("gazda.invitations.timezone.now", return_value=ISSUE_TIME + timedelta(hours=24)):
            response = csrf_post(self.guest, target, PASSWORDS)
            self.assertContains(response, "Indítson új regisztrációt", status_code=400)
            self.assertContains(response, "kérjen új meghívót", status_code=400)
        self.assertNotIn(SESSION_KEY, self.guest.session)
        self.assertEqual(Account.objects.count(), 1)
        self.assertEqual(Invitation.objects.count(), 1)

    def test_ac06_expiry_rechecked_after_post_has_seen_live_token(self):
        with patch("gazda.invitations.timezone.now", return_value=ISSUE_TIME):
            target = self.issue()
            self.assertEqual(self.guest.get(target).status_code, 200)
        boundary = ISSUE_TIME + timedelta(hours=24)
        with patch("gazda.invitations.timezone.now", side_effect=[boundary - timedelta(microseconds=1), boundary]):
            response = csrf_post(self.guest, target, PASSWORDS)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Invitation.objects.count(), 1)
        self.assertEqual(Account.objects.count(), 1)
        self.assertNotIn(SESSION_KEY, self.guest.session)

    def test_ac07_ac09_two_routes_login_logout_profile_isolation_and_access(self):
        guest_target = self.issue()
        other_email = "admin-ut@example.test"
        admin_target = self.issue(NEW | {"email": other_email}, client=self.admin, route=NEW_USER)
        for route in (PROFILE, NEW_USER, CONFIGURATION):
            self.assertRedirects(self.guest.get(route), LOGIN)
        people = []
        for target, email, data in ((guest_target, EMAIL, PROFILE_A), (admin_target, other_email, PROFILE_U)):
            visitor = Client(enforce_csrf_checks=True)
            self.assertEqual(visitor.get(target).status_code, 200)
            result = csrf_post(visitor, target, PASSWORDS)
            self.assertRedirects(result, "/", fetch_redirect_response=False)
            account = Account.objects.get(email=email, role=Account.Role.USER)
            self.assertEqual(visitor.session[SESSION_KEY], str(account.pk))
            self.assertTrue(account.check_password(PASSWORD))
            self.assertNotEqual(account.password, PASSWORD)
            self.assertContains(visitor.get("/", follow=True), "Profil mentése")
            self.assertContains(visitor.get(PROFILE), "Profil mentése")
            for route in (NEW_USER, CONFIGURATION):
                self.assertEqual(visitor.get(route).status_code, 403)
                self.assertEqual(csrf_post(visitor, route, {}).status_code, 403)
            self.assertRedirects(csrf_post(visitor, PROFILE, data), PROFILE)
            self.assertRedirects(csrf_post(visitor, LOGOUT, {}), LOGIN)
            self.assertEqual(visitor.get(target).status_code, 400)
            self.assertRedirects(csrf_post(visitor, LOGIN, {"email": email, "password": PASSWORD}), PROFILE)
            people.append((visitor, account, data))
        for (visitor, account, data), (_, foreign, other) in (people, people[::-1]):
            page = visitor.get(PROFILE, {"owner_id": foreign.pk})
            self.assertNotContains(page, data["family_name"], status_code=400)
            self.assertNotContains(page, other["family_name"], status_code=400)
            self.assertEqual(csrf_post(visitor, PROFILE, other | {"owner_id": foreign.pk}).status_code, 400)
            self.assertEqual(FarmerProfile.objects.get(owner=account).family_name, data["family_name"])

    def test_ac08_authenticated_and_guest_input_boundaries(self):
        target = self.issue()
        before = self.snapshot()
        for route, data in ((REGISTER, NEW), (target, PASSWORDS)):
            self.assertRedirects(self.admin.get(route), "/", fetch_redirect_response=False)
            self.assertRedirects(csrf_post(self.admin, route, data), "/", fetch_redirect_response=False)
            self.assertEqual(self.admin.session[SESSION_KEY], str(Account.objects.get(role="admin").pk))
            self.assertEqual(self.guest.post(route, data).status_code, 403)
            for extra in ("role", "id", "owner_id", "next"):
                self.assertEqual(csrf_post(self.guest, route, data | {extra: "x"}).status_code, 400)
            field = next(iter(data))
            self.assertEqual(
                csrf_post(self.guest, route, data | {field: SimpleUploadedFile("minta.txt", b"minta")}).status_code,
                400,
            )
            for method in ("HEAD", "OPTIONS", "PUT", "DELETE"):
                self.assertEqual(self.guest.generic(method, route).status_code, 405)
            self.assertIn("no-store", self.guest.get(route)["Cache-Control"])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(Account.objects.count(), 1)
        self.assertRedirects(csrf_post(self.admin, LOGOUT, {}), LOGIN)
        self.assertEqual(self.admin.get(target).status_code, 200)
        self.assertRedirects(csrf_post(self.admin, target, PASSWORDS), "/", fetch_redirect_response=False)
        self.assertEqual(Account.objects.get(pk=self.admin.session[SESSION_KEY]).email, EMAIL)

    def test_ac10_footer_uses_active_setting_once(self):
        target = self.issue()
        for version in ("0.1.2-dev", "minta-verzio"):
            with override_settings(MAIR_VERSION=version):
                for client, paths in ((self.guest, (LOGIN, REGISTER, target)), (self.admin, (PROFILE, NEW_USER, CONFIGURATION))):
                    for path in paths:
                        self.assertContains(client.get(path), f"<span>{version}</span></footer>", count=1)


class RegistrationRaceTest(TransactionTestCase):
    def test_ac04_concurrent_issuance_with_independent_sqlite_connections(self):
        self.assertTrue(str(connection.settings_dict["NAME"]).endswith(".sqlite3"))
        Configuration.objects.get_or_create()
        admin = admin_client()
        for routes in ((REGISTER, REGISTER), (REGISTER, NEW_USER)):
            with self.subTest(routes=routes):
                ready = Barrier(2, timeout=15)
                identities = set()

                def simultaneous(request, **values):
                    connection.ensure_connection()
                    identities.add(id(connection.connection))
                    ready.wait()
                    return issue_invitation(request, **values)

                def submit(spec):
                    index, route = spec
                    try:
                        client = Client(enforce_csrf_checks=True)
                        if route == NEW_USER:
                            client.cookies = admin.cookies.copy()
                        client.get(route)
                        name = f"Minta {index}"
                        result = csrf_post(client, route, {"name": name, "email": "  PARHUZAMOS@example.test "})
                        return result.status_code, result.get("Location"), name
                    finally:
                        close_old_connections()

                with patch("gazda.views.issue_invitation", simultaneous), ThreadPoolExecutor(2) as pool:
                    outcomes = list(pool.map(submit, enumerate(routes)))
                self.assertEqual(len(identities), 2)
                self.assertEqual(outcomes[0][:2], (302, LOGIN))
                if routes[1] == REGISTER:
                    self.assertEqual(outcomes[1][:2], (302, LOGIN))
                else:
                    self.assertIn(outcomes[1][:2], ((302, NEW_USER), (200, None)))
                [message] = mail.outbox
                self.assertEqual(message.to, ["parhuzamos@example.test"])
                row = Invitation.objects.get(email="parhuzamos@example.test")
                self.assertEqual(row.invite_hours, 24)
                if routes[1] == NEW_USER:
                    self.assertEqual(row.name, outcomes[int(outcomes[1][0] == 302)][2])
                else:
                    self.assertIn(row.name, [name for _, _, name in outcomes])
                self.assertEqual(Client().get(captured_target(message).path).status_code, 200)
                self.assertEqual(Account.objects.count(), 1)
                row.delete()
                mail.outbox.clear()
