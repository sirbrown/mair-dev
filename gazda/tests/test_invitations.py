from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

from django.core import mail
from django.db import IntegrityError, close_old_connections, connection, transaction
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from gazda.forms import FirstPasswordForm
from gazda.invitations import signer
from gazda.models import Account, Configuration, FarmerProfile, Invitation
from gazda.tests.test_journey import CONFIGURATION, LOGIN, LOGOUT, NEW_USER, PASSWORD, PROFILE, csrf_post

NEW = {"name": "  Minta Címzett  ", "email": " Recipient@Example.Test "}
EMAIL = "recipient@example.test"
PASSWORDS = {"password": PASSWORD, "confirm_password": PASSWORD}
ISSUE_TIME = datetime(2026, 2, 1, tzinfo=timezone.utc)


def without_error_id(response):
    identifier = response.headers["X-Error-ID"].encode()
    assert response.content.count(identifier) == 1
    return response.content.replace(identifier, b"[hibaazonosito]")


def captured_target(message):
    return urlsplit(message.body.strip().splitlines()[-1])


def admin_client(*, csrf=True):
    admin = Account.objects.create_user("admin@example.test", "Minta Admin", PASSWORD, role="admin")
    client = Client(enforce_csrf_checks=csrf)
    client.force_login(admin)
    client.get(NEW_USER)
    return client


class InvitationTest(TestCase):
    def setUp(self):
        self.admin = admin_client()

    def issue(self, data=None):
        response = csrf_post(self.admin, NEW_USER, NEW if data is None else data)
        self.assertEqual(response.status_code, 302)
        return captured_target(mail.outbox[-1]).path

    def test_ac2_configuration_default_validation_csrf_roles_and_persistence(self):
        guest = Client(enforce_csrf_checks=True)
        user = Client(enforce_csrf_checks=True)
        user.force_login(Account.objects.create_user("user@example.test", "Minta User", PASSWORD, role="user"))
        self.assertNotContains(guest.get(LOGIN), "Adminisztráció")
        self.assertNotContains(user.get(PROFILE), "Adminisztráció")
        self.assertContains(self.admin.get(CONFIGURATION), "Konfiguráció")
        for path in (CONFIGURATION, NEW_USER):
            self.assertRedirects(guest.get(path), LOGIN)
            self.assertRedirects(guest.post(path, {"invite_hours": 7}), LOGIN)
            self.assertEqual(user.get(path).status_code, 403)
            self.assertEqual(csrf_post(user, path, {"invite_hours": 7}).status_code, 403)
        self.assertEqual(self.admin.post(CONFIGURATION, {"invite_hours": 7}).status_code, 403)
        self.assertEqual(Configuration.objects.get().invite_hours, 24)
        self.assertFalse(Invitation.objects.exists())
        self.assertEqual(mail.outbox, [])
        for bad in ({}, {"invite_hours": ""}, {"invite_hours": "1.0"}, {"invite_hours": "1.5"},
                    {"invite_hours": 0}, {"invite_hours": -1}, {"invite_hours": 2147483648}):
            response = csrf_post(self.admin, CONFIGURATION, bad)
            self.assertEqual(response.status_code, 200)
            self.assertIn("invite_hours", response.context["form"].errors)
            self.assertEqual(Configuration.objects.get().invite_hours, 24)
        self.assertRedirects(csrf_post(self.admin, CONFIGURATION, {"invite_hours": 2147483647}), CONFIGURATION)
        self.assertEqual(Configuration.objects.get().invite_hours, 2147483647)
        again = Client()
        again.force_login(Account.objects.get(role="admin"))
        self.assertEqual(again.get(CONFIGURATION).context["form"]["invite_hours"].value(), 2147483647)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Configuration.objects.create(singleton=2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Configuration.objects.update(invite_hours=0)

    def test_ac3_only_name_and_email_one_normalized_pending_invite_no_login(self):
        self.assertEqual(list(self.admin.get(NEW_USER).context["form"].fields), ["name", "email"])
        self.assertEqual(self.admin.post(NEW_USER, NEW).status_code, 403)
        for extra in ("password", "confirm_password", "role", "extra"):
            self.assertEqual(csrf_post(self.admin, NEW_USER, NEW | {extra: "irrelevant"}).status_code, 400)
        self.assertIn("email", csrf_post(self.admin, NEW_USER, NEW | {"email": " ADMIN@EXAMPLE.TEST "}).context["form"].errors)
        self.assertFalse(Invitation.objects.exists())
        self.assertEqual(mail.outbox, [])
        target = self.issue()
        self.assertContains(self.admin.get(NEW_USER), "helyi levélbefogóba került")
        self.assertEqual(Account.objects.count(), 1)
        self.assertRedirects(Client().get(PROFILE), LOGIN)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].recipients(), [EMAIL])
        uri = captured_target(mail.outbox[0])
        self.assertEqual((uri.scheme, uri.hostname, uri.query, uri.fragment), ("http", "127.0.0.1", "", ""))
        self.assertEqual(mail.outbox[0].body.count("http"), 1)
        self.assertNotIn(PASSWORD, mail.outbox[0].body)
        row = Invitation.objects.get()
        self.assertEqual((row.email, row.name, row.invite_hours), (EMAIL, "Minta Címzett", 24))
        self.assertEqual(row.issued_at.utcoffset(), timedelta())
        self.assertTrue(signer().unsign(target.split("/")[2]) == row.pk.hex, "Nem csak az azonosító van aláírva.")
        again = csrf_post(self.admin, NEW_USER, NEW | {"email": EMAIL.upper(), "name": "Más név"})
        self.assertIn("email", again.context["form"].errors)
        self.assertTrue(Invitation.objects.get() == row)
        self.assertEqual(Invitation.objects.get().name, "Minta Címzett")
        self.assertEqual(len(mail.outbox), 1)

    def test_ac4_retry_consumption_uniform_invalid_response_and_fresh_login(self):
        target = self.issue()
        visitor = Client(enforce_csrf_checks=True)
        response = visitor.get(target)
        self.assertEqual(visitor.get(target).status_code, 200)
        self.assertNotIn("X-Error-ID", response)
        self.assertEqual(response["Referrer-Policy"], "no-referrer")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertTrue(target.encode() not in response.content, "A választest tartalmazza a meghívó útját.")
        self.assertEqual(list(response.context["form"].fields), ["password", "confirm_password"])
        self.assertEqual(visitor.post(target, PASSWORDS).status_code, 403)
        self.assertIn("confirm_password", csrf_post(visitor, target, PASSWORDS | {"confirm_password": "Másik123"}).context["form"].errors)
        self.assertEqual(csrf_post(visitor, target, PASSWORDS | {"role": "admin"}).status_code, 400)
        self.assertEqual(Invitation.objects.count(), 1)
        self.assertFalse(Account.objects.filter(email=EMAIL).exists())
        self.assertRedirects(csrf_post(visitor, target, PASSWORDS), "/", fetch_redirect_response=False)
        self.assertFalse(Invitation.objects.exists())
        candidate = Account.objects.get(email=EMAIL)
        self.assertEqual((candidate.name, candidate.role, candidate.is_active), ("Minta Címzett", "user", True))
        self.assertTrue(candidate.check_password(PASSWORD))
        self.assertNotEqual(candidate.password, PASSWORD)
        self.assertFalse(FarmerProfile.objects.filter(owner=candidate).exists())
        self.assertEqual(visitor.session["_auth_user_id"], str(candidate.pk))
        self.assertContains(visitor.get(PROFILE), "Profil mentése")
        self.assertRedirects(csrf_post(visitor, LOGOUT, {}), LOGIN)
        self.assertRedirects(visitor.get(PROFILE), LOGIN)
        login = Client()
        self.assertRedirects(login.post(LOGIN, {"email": EMAIL, "password": PASSWORD}), PROFILE)
        self.assertContains(login.get(PROFILE), "Profil mentése")
        expected = visitor.get(target)
        unknown = reverse("redeem_invitation", args=[signer().sign(uuid4().hex)])
        for candidate in (target, target[:-1] + "z/", unknown, "/meghivas//"):
            for invalid in (visitor.get(candidate), csrf_post(visitor, candidate, PASSWORDS)):
                self.assertContains(invalid, "A meghívó nem érvényes", status_code=400)
                self.assertEqual(without_error_id(invalid), without_error_id(expected))
                self.assertEqual(invalid["Referrer-Policy"], "no-referrer")
                self.assertIn("no-store", invalid["Cache-Control"])
                self.assertNotContains(invalid, EMAIL, status_code=400)
        self.assertEqual(Account.objects.count(), 2)

    def test_ac4_no_referrer_browser_post_still_requires_same_origin_and_csrf(self):
        target = self.issue()
        visitor = Client(enforce_csrf_checks=True)
        visitor.get(target)
        navigation = {
            "HTTP_ORIGIN": "null", "HTTP_SEC_FETCH_SITE": "same-origin",
            "HTTP_SEC_FETCH_MODE": "navigate", "HTTP_SEC_FETCH_DEST": "document",
        }
        token = {"csrfmiddlewaretoken": visitor.cookies["csrftoken"].value}
        self.assertEqual(visitor.post(target, PASSWORDS, **navigation).status_code, 403)
        for changes in ({"HTTP_SEC_FETCH_SITE": "cross-site"}, {"HTTP_SEC_FETCH_SITE": "same-site"},
                        {"HTTP_SEC_FETCH_SITE": ""}, {"HTTP_SEC_FETCH_MODE": "cors"},
                        {"HTTP_ORIGIN": "https://outside.example.test"}):
            self.assertEqual(visitor.post(target, PASSWORDS | token, **(navigation | changes)).status_code, 403)
        self.assertEqual(visitor.post(LOGIN, PASSWORDS | token, **navigation).status_code, 403)
        self.assertFalse(Account.objects.filter(email=EMAIL).exists())
        self.assertEqual(Invitation.objects.count(), 1)
        self.assertRedirects(visitor.post(target, PASSWORDS | token, **navigation), "/", fetch_redirect_response=False)

    def test_ac5_frozen_24_and_1_hour_limits_and_reissue(self):
        with patch("gazda.invitations.timezone.now", return_value=ISSUE_TIME):
            old = self.issue()
            self.assertRedirects(csrf_post(self.admin, CONFIGURATION, {"invite_hours": 1}), CONFIGURATION)
            short = self.issue(NEW | {"email": "short@example.test"})
            self.assertRedirects(csrf_post(self.admin, CONFIGURATION, {"invite_hours": 2}), CONFIGURATION)
        visitor = Client(enforce_csrf_checks=True)
        self.assertEqual(sorted(Invitation.objects.values_list("invite_hours", flat=True)), [1, 24])
        for hours, target in ((1, short), (24, old)):
            boundary = ISSUE_TIME + timedelta(hours=hours)
            with patch("gazda.invitations.timezone.now", return_value=boundary - timedelta(microseconds=1)):
                self.assertEqual(visitor.get(target).status_code, 200)
            with patch("gazda.invitations.timezone.now", return_value=boundary):
                error = visitor.get(target)
                self.assertContains(error, "A meghívó nem érvényes", status_code=400)
                self.assertEqual(without_error_id(csrf_post(visitor, target, PASSWORDS)), without_error_id(error))
        with patch("gazda.invitations.timezone.now", return_value=ISSUE_TIME + timedelta(hours=24)):
            new = self.issue()
            self.assertTrue(new != old, "Az új meghívó azonosítója nem változott.")
            self.assertEqual(visitor.get(old).status_code, 400)
            self.assertEqual(visitor.get(new).status_code, 200)
        self.assertEqual(Invitation.objects.get(email=EMAIL).invite_hours, 2)
        self.assertFalse(Account.objects.filter(email=EMAIL).exists())

    def test_ac6_capture_failure_rolls_back_first_issue_and_expired_replacement(self):
        for failure in ({"side_effect": OSError}, {"return_value": 0}):
            with patch("gazda.invitations.send_mail", **failure):
                failed = csrf_post(self.admin, NEW_USER, NEW)
            self.assertContains(failed, "Próbálkozzon újra")
            self.assertFalse(Invitation.objects.exists())
            self.assertEqual(mail.outbox, [])
        with patch("gazda.invitations.timezone.now", return_value=ISSUE_TIME):
            self.issue()
        old = Invitation.objects.get()
        with patch("gazda.invitations.timezone.now", return_value=ISSUE_TIME + timedelta(hours=24)):
            with patch("gazda.invitations.send_mail", side_effect=OSError):
                self.assertContains(csrf_post(self.admin, NEW_USER, NEW), "Próbálkozzon újra")
        self.assertEqual(Invitation.objects.get().pk, old.pk)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(Account.objects.count(), 1)

    def test_ac6_file_backend_private_and_not_static(self):
        with TemporaryDirectory() as root:
            capture = Path(root) / "capture"
            with override_settings(EMAIL_BACKEND="gazda.mail.PrivateFileBackend", EMAIL_FILE_PATH=capture):
                self.assertRedirects(csrf_post(self.admin, NEW_USER, NEW), NEW_USER)
                self.assertEqual(capture.stat().st_mode & 0o777, 0o700)
                files = list(capture.iterdir())
                self.assertEqual(len(files), 1)
                self.assertIn("To: " + EMAIL, files[0].read_text())
                self.assertEqual(self.admin.get("/.mair-mail/" + files[0].name).status_code, 404)
                self.assertEqual(self.admin.get("/static/" + files[0].name).status_code, 404)
            with override_settings(
                EMAIL_BACKEND="gazda.mail.PrivateFileBackend", EMAIL_FILE_PATH=capture, STATIC_ROOT=root
            ):
                another = NEW | {"email": "other@example.test"}
                self.assertContains(csrf_post(self.admin, NEW_USER, another), "Próbálkozzon újra")
                self.assertFalse(Invitation.objects.filter(email=another["email"]).exists())


class InvitationRaceTest(TransactionTestCase):
    def test_ac5_parallel_consumption_on_file_sqlite(self):
        self.assertTrue(str(connection.settings_dict["NAME"]).endswith(".sqlite3"))
        Configuration.objects.get_or_create()
        admin = admin_client()
        self.assertEqual(csrf_post(admin, NEW_USER, NEW).status_code, 302)
        target = captured_target(mail.outbox[0]).path
        original = FirstPasswordForm.is_valid
        ready = Barrier(2, timeout=15)

        def synchronize(form):
            valid = original(form)
            if valid:
                ready.wait()
            return valid

        def submit(_):
            try:
                recipient = Client(enforce_csrf_checks=True)
                if recipient.get(target).status_code != 200:
                    raise AssertionError("A párhuzamos próba nem kapott érvényes űrlapot.")
                result = csrf_post(recipient, target, PASSWORDS)
                return (result.status_code, result.get("Location"), recipient.session.get("_auth_user_id"))
            finally:
                close_old_connections()

        with patch.object(FirstPasswordForm, "is_valid", synchronize), ThreadPoolExecutor(2) as pool:
            outcomes = sorted(pool.map(submit, (1, 2)))
        self.assertEqual([outcome[0] for outcome in outcomes], [302, 400])
        account = Account.objects.get(email=EMAIL, role="user")
        self.assertEqual(outcomes, [(302, "/", str(account.pk)), (400, None, None)])
        self.assertFalse(Invitation.objects.exists())
