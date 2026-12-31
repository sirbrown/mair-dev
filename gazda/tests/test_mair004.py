from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext as no_patch, redirect_stderr
from datetime import timedelta
from io import StringIO
import json
import logging
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from unittest.mock import patch
from uuid import UUID

from django.conf import settings
from django.contrib.auth import SESSION_KEY
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connection
from django.http import HttpResponse
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import path
from django.utils import timezone

from gazda import error_tracking
from gazda.account_views import confirmation
from gazda.forms import BankRowForm, ConfigurationForm, ProfileForm
from gazda.models import Account, BankAccount, Configuration, FarmerProfile, Invitation, SetupReservation
from gazda.profile_fields import OPTIONAL_FIELDS
from gazda.views import require_farmer_profile
from mair.urls import handler400, handler403, handler404, handler500, urlpatterns as main_urls
from .test_invitations import NEW_USER, PASSWORDS, captured_target, without_error_id
from .test_journey import CONFIGURATION, LOGIN, PROFILE, PROFILE_A, PASSWORD, SETUP, csrf_post

LIST = "/felhasznalok/"
REGISTER = "/belepes/regisztracio/"
NEW_PASSWORD = "Minta321New"
MESSAGE = "synthetic-exception-marker"


def crash(request):
    raise RuntimeError(MESSAGE)


urlpatterns = [*main_urls, path("mesterséges-hiba/", crash)]


def account(label, role="user", active=True):
    result = Account.objects.create_user(email=f"{label}@example.test", name=f"Minta {label}",
                                         password=PASSWORD, role=role)
    if not active:
        Account.objects.filter(pk=result.pk).update(is_active=False)
        result.refresh_from_db()
    return result


def browser(user=None):
    client = Client(enforce_csrf_checks=True)
    if user:
        client.force_login(user)
    client.get(PROFILE if user else LOGIN)
    return client


def action(target, operation):
    return f"{LIST}{target.pk}/{operation}/"


def payload(*numbers):
    return {
        "bank-TOTAL_FORMS": str(len(numbers)), "bank-INITIAL_FORMS": "0",
        **{f"bank-{i}-number": number for i, number in enumerate(numbers)},
    }


class LifecycleTest(TestCase):
    def setUp(self):
        Configuration.objects.get_or_create()
        SetupReservation.objects.create()
        self.admin = account("admin", "admin")
        self.operator = browser(self.admin)
        self.target = account("target")
        self.guest = browser()
        self.user = browser(self.target)

    def test_ac03_filters_invitation_roles_and_gates(self):
        self.assertContains(self.operator.get(LIST + "?allapot=inaktiv"), "Nincs a szűrésnek megfelelő fiók")
        self.assertContains(self.operator.get(LIST + "?allapot=aktiv"), self.target.email)
        pending = {"name": "Minta meghívott", "email": "new@example.test"}
        self.assertRedirects(csrf_post(self.operator, NEW_USER, pending), NEW_USER)
        for route in [LIST, NEW_USER, *(action(self.target, suffix) for suffix in
                                       ("szerep", "jelszo", "inaktivalas", "reaktivalas", "torles"))]:
            for client, expected in ((self.guest, 302), (self.user, 403)):
                self.assertEqual(client.get(route).status_code, expected)
                self.assertEqual(csrf_post(client, route, {}).status_code, expected)
        for version, role, access in ((1, "admin", 200), (2, "user", 403)):
            self.assertRedirects(csrf_post(self.operator, action(self.target, "szerep"),
                                           {"version": version, "role": role}), LIST)
            self.assertEqual(self.user.get(LIST).status_code, access)

    def test_ac04_disable_reactivate_through_both_channels(self):
        saved = FarmerProfile.objects.create(owner=self.target, **PROFILE_A)
        for operation in ("admin", "vendég"):
            with self.subTest(operation=operation):
                self.target.refresh_from_db()
                old_session = browser(self.target).cookies["sessionid"].value
                self.assertRedirects(csrf_post(self.operator, action(self.target, "inaktivalas"),
                                               {"version": self.target.version}), LIST)
                self.target.refresh_from_db()
                self.assertFalse(self.target.is_active)
                visitor = browser()
                self.assertContains(csrf_post(visitor, LOGIN, {"email": self.target.email, "password": PASSWORD}),
                                    "e-mail-cím vagy jelszó hibás")
                if operation == "admin":
                    result = csrf_post(self.operator, action(self.target, "reaktivalas"), {"version": self.target.version})
                    self.assertRedirects(result, LIST)
                else:
                    self.assertRedirects(csrf_post(visitor, REGISTER, {"name": "Eltérő", "email": self.target.email}), LOGIN)
                link = captured_target(mail.outbox[-1]).path
                invite = Invitation.objects.get()
                self.assertEqual(invite.purpose, Invitation.Purpose.REACTIVATE)
                self.assertEqual(visitor.get(link).status_code, 200)
                self.target.refresh_from_db()
                self.assertFalse(self.target.is_active)
                self.assertEqual(csrf_post(visitor, link, PASSWORDS).status_code, 302)
                self.assertEqual(int(visitor.session[SESSION_KEY]), self.target.pk)
                self.target.refresh_from_db()
                self.assertTrue(self.target.is_active)
                self.assertEqual((self.target.role, self.target.name), ("user", "Minta target"))
                self.assertEqual(self.target.farmer_profile.pk, saved.pk)
                stale = Client()
                stale.cookies["sessionid"] = old_session
                self.assertRedirects(stale.get(PROFILE), LOGIN)

    def test_ac05_password_reset_binding_deadline_and_retry(self):
        reset = action(self.target, "jelszo")
        post = {"version": 1}
        with patch("gazda.invitations.send_mail", side_effect=OSError(MESSAGE)):
            self.assertEqual(csrf_post(self.operator, reset, post).status_code, 503)
        self.assertFalse(Invitation.objects.exists())
        self.assertRedirects(csrf_post(self.operator, reset, post), LIST)
        issued = Invitation.objects.get()
        link = captured_target(mail.outbox[-1]).path
        self.assertEqual(mail.outbox[-1].to, [self.target.email])
        self.assertEqual(csrf_post(self.operator, reset, post).status_code, 409)
        self.assertEqual(Invitation.objects.get().issued_at, issued.issued_at)
        self.assertRedirects(csrf_post(browser(), LOGIN, {"email": self.target.email, "password": PASSWORD}), PROFILE)
        self.assertRedirects(self.operator.get(link), "/", fetch_redirect_response=False)
        self.assertEqual(self.guest.get(link).status_code, 200)
        Invitation.objects.update(purpose=Invitation.Purpose.REACTIVATE)
        self.assertEqual(self.guest.get(link).status_code, 400)
        Invitation.objects.update(purpose=Invitation.Purpose.RESET)
        with patch("gazda.invitations.timezone.now", return_value=issued.issued_at + timedelta(hours=issued.invite_hours)):
            self.assertEqual(self.guest.get(link).status_code, 400)
        self.assertEqual(self.guest.get(link[:-1] + "z/").status_code, 400)
        self.assertRedirects(csrf_post(self.guest, link, dict.fromkeys(PASSWORDS, NEW_PASSWORD)), LOGIN)
        self.assertNotIn(SESSION_KEY, self.guest.session)
        self.assertRedirects(self.user.get(PROFILE), LOGIN)
        self.assertEqual(self.guest.get(link).status_code, 400)
        self.assertContains(csrf_post(self.guest, LOGIN, {"email": self.target.email, "password": PASSWORD}), "jelszó hibás")
        self.assertRedirects(csrf_post(self.guest, LOGIN, {"email": self.target.email, "password": NEW_PASSWORD}), PROFILE)

    def test_ac06_last_admin_and_self_disable(self):
        signed = {"confirmation": confirmation(self.admin, self.admin), "email": self.admin.email}
        for op, data in (("szerep", {"version": 1, "role": "user"}), ("inaktivalas", {"version": 1}), ("torles", signed)):
            self.assertEqual(csrf_post(self.operator, action(self.admin, op), data).status_code, 409)
        other = account("second", "admin")
        self.assertRedirects(csrf_post(self.operator, action(self.admin, "inaktivalas"), {"version": 1}), LOGIN)
        self.assertNotIn(SESSION_KEY, self.operator.session)
        self.assertTrue(other.is_active)

    def test_ac07_delete_confirmation_atomic_cascade_and_old_link(self):
        other = account("other")
        other_profile = FarmerProfile.objects.create(owner=other, **PROFILE_A)
        target_profile = FarmerProfile.objects.create(owner=self.target, **PROFILE_A)
        BankAccount.objects.create(profile=target_profile, position=0, number="00000000-00000001")
        self.assertRedirects(csrf_post(self.operator, action(self.target, "jelszo"), {"version": 1}), LIST)
        old_link = captured_target(mail.outbox[-1]).path
        url = action(self.target, "torles")
        page = self.operator.get(url)
        self.assertContains(page, self.target.email)
        self.assertContains(page, "Mégse")
        self.assertTrue(Account.objects.filter(pk=self.target.pk).exists())
        data = {"confirmation": page.context["form"].initial["confirmation"], "email": self.target.email}
        self.assertContains(csrf_post(self.operator, url, data | {"email": self.target.email.upper()}), "pontosan egyeznie")
        self.assertEqual(csrf_post(self.operator, action(other, "torles"), data).status_code, 409)
        actual_delete = Account.delete

        def failing_delete(target):
            actual_delete(target)
            raise RuntimeError(MESSAGE)

        self.operator.raise_request_exception = False
        with patch.object(Account, "delete", failing_delete):
            self.assertEqual(csrf_post(self.operator, url, data).status_code, 500)
        self.assertTrue(Invitation.objects.filter(account=self.target).exists())
        self.assertTrue(BankAccount.objects.filter(profile=target_profile).exists())
        self.assertTrue(Account.objects.filter(pk=self.target.pk).exists())
        self.assertRedirects(csrf_post(self.operator, url, data), LIST)
        self.assertFalse(Account.objects.filter(pk=self.target.pk).exists())
        self.assertFalse(FarmerProfile.objects.filter(pk=target_profile.pk).exists())
        self.assertFalse(BankAccount.objects.filter(profile=target_profile).exists())
        self.assertFalse(Invitation.objects.exists())
        self.assertTrue(FarmerProfile.objects.filter(pk=other_profile.pk).exists())
        self.assertTrue(SetupReservation.objects.exists())
        account("target")
        self.assertEqual(self.guest.get(old_link).status_code, 400)

    def test_ac08_csrf_methods_injection_and_public_uniformity(self):
        url = action(self.target, "szerep")
        self.assertEqual(self.operator.post(url, {"role": "admin", "version": 1}).status_code, 403)
        self.assertEqual(self.operator.get(url).status_code, 405)
        self.assertEqual(csrf_post(self.operator, url, {"role": "admin", "version": 1, "is_active": 0}).status_code, 400)
        self.assertEqual(csrf_post(self.operator, url, {"role": "admin", "version": 2}).status_code, 409)
        self.assertEqual(csrf_post(self.user, url, {"role": "admin", "version": 1}).status_code, 403)
        self.assertEqual(Account.objects.get(pk=self.target.pk).role, "user")
        other_admin = account("supervisor", "admin")
        operator = browser(other_admin)
        from gazda.account_views import take_writer_slot
        def demote():
            take_writer_slot()
            Account.objects.filter(pk=other_admin.pk).update(role="user", version=2)
        with patch("gazda.account_views.take_writer_slot", demote):
            self.assertEqual(csrf_post(operator, url, {"role": "admin", "version": 1}).status_code, 403)
        inactive = account("sleeping", active=False)
        texts = []
        for address, failed in ((self.target.email, False), ("unknown@example.test", False),
                                (inactive.email, False), (inactive.email, False), ("fail@example.test", True)):
            with patch("gazda.invitations.send_mail", side_effect=OSError(MESSAGE)) if failed else no_patch():
                response = csrf_post(self.guest, REGISTER, {"email": address, "name": "Minta"})
            self.assertEqual(response.status_code, 302)
            next_page = self.guest.get(LOGIN)
            self.assertEqual(response["X-Error-ID"], next_page["X-Error-ID"])
            texts.append(re.sub(rb'(?<=value=")[A-Za-z0-9]{64}(?=")', b"csrf", without_error_id(next_page)))
        self.assertTrue(all(text == texts[0] for text in texts))

    def test_ac09_ac10_ac11_profile_edit_validation_and_isolation(self):
        gate = require_farmer_profile(lambda request: HttpResponse("ok"))
        from django.test import RequestFactory
        request = RequestFactory().get("/")
        request.user = self.target
        self.assertEqual(gate(request).status_code, 403)
        self.assertFalse(FarmerProfile.objects.exists())
        optional = {name: "0000123" for name in OPTIONAL_FIELDS} | {
            "site_country_code": "HU", "site_postal_code": "A-1", "site_address": "Próba utca",
        }
        original = ("00000000-00000001", "HU00abc12345678")
        self.assertRedirects(csrf_post(self.user, PROFILE, PROFILE_A | optional | payload(*original)), PROFILE)
        self.assertEqual(gate(request).status_code, 200)
        profile = FarmerProfile.objects.get(owner=self.target)
        for name, value in optional.items():
            self.assertEqual(getattr(profile, name), value)
            self.assertContains(self.user.get(PROFILE), value)
        self.assertEqual(tuple(profile.bank_accounts.values_list("number", flat=True)), original)
        edit = PROFILE_A | optional | {"mode": "edit", "version": 1, "city": "Javított", "felir_id": ""}
        self.assertContains(self.user.get(PROFILE + "?szerkesztes=1"), original[1])
        self.assertContains(csrf_post(self.user, PROFILE, edit | payload(original[0], "INVALID")), "nemzetközi számlaszámot")
        self.assertContains(csrf_post(self.user, PROFILE, edit | {"given_name": ""} | payload(*original)), "kötelező")
        profile.refresh_from_db()
        self.assertEqual(profile.version, 1)
        self.assertEqual(tuple(profile.bank_accounts.values_list("number", flat=True)), original)
        updated = "00000001-12345678-87654321"
        self.assertRedirects(csrf_post(self.user, PROFILE, edit | payload(updated, original[1]) | {"bank-1-DELETE": "on"}), PROFILE)
        profile.refresh_from_db()
        self.assertEqual((profile.city, profile.felir_id, profile.version), ("Javított", "", 2))
        self.assertEqual(list(profile.bank_accounts.values_list("number", flat=True)), [updated])
        self.assertEqual(csrf_post(self.user, PROFILE, edit | payload(updated)).status_code, 409)
        self.assertEqual(csrf_post(self.user, PROFILE, PROFILE_A).status_code, 409)
        second_user = browser(account("isolated"))
        for client in (self.operator, second_user):
            self.assertNotContains(client.get(PROFILE), updated)
            self.assertNotContains(client.get(PROFILE, {"owner": self.target.pk}), updated, status_code=400)
            self.assertEqual(csrf_post(client, PROFILE, edit | payload(updated) | {"bank-0-id": 1}).status_code, 400)
            self.assertEqual(csrf_post(client, PROFILE, PROFILE_A | {"owner_id": self.target.pk}).status_code, 400)
            self.assertEqual(csrf_post(client, PROFILE, PROFILE_A | {"file": SimpleUploadedFile("minta.txt", b"minta")}).status_code, 400)

    def test_ac10_xsd_boundaries(self):
        for number in ("00" + "0"*15, "Hu00" + "0"*11, "HU00" + "0"*10,
                       "HU00" + "0"*31, "1"*8 + "-" + "1"*8 + "\n"):
            self.assertFalse(BankRowForm({"number": number}).is_valid())
        for number in ("HU00" + "a"*11, "HU00" + "z"*30, "0"*8 + "-" + "1"*8, ""):
            self.assertTrue(BankRowForm({"number": number}).is_valid())
        for field, value in (("address_card_number", "0"*9), ("felir_id", "x"*51), ("felir_id", " \t "),
                             ("site_country_code", "Hu"), ("site_postal_code", "A "), ("site_city", "x"*256)):
            self.assertFalse(ProfileForm(PROFILE_A | {field: value}).is_valid())
        self.assertTrue(ProfileForm(PROFILE_A | {"address_card_number": "0"*8, "felir_id": "0"*50}).is_valid())




class ParallelTest(TransactionTestCase):
    def setUp(self):
        Configuration.objects.get_or_create()
        SetupReservation.objects.create()

    def race(self, *jobs):
        start = Barrier(len(jobs), timeout=12)
        def run(job):
            close_old_connections()
            try:
                connection.ensure_connection()
                start.wait()
                return id(connection.connection), job()
            finally:
                close_old_connections()
        with ThreadPoolExecutor(len(jobs)) as executor:
            results = list(executor.map(run, jobs))
        self.assertEqual(len({result[0] for result in results}), len(jobs))
        return sorted(result[1] for result in results)

    def test_ac06_admins_mutually_disable(self):
        first, second = account("a", "admin"), account("b", "admin")
        a, b = browser(first), browser(second)
        def work(client, target):
            response = csrf_post(client, action(target, "inaktivalas"), {"version": 1})
            return response.headers.get("Location") == LIST
        self.assertEqual(self.race(lambda: work(a, second), lambda: work(b, first)), [False, True])
        self.assertEqual(list(Account.objects.order_by("is_active").values_list("version", flat=True)), [2, 1])
        self.assertEqual(Account.objects.filter(is_active=True, role="admin").count(), 1)

    def test_ac08_configuration_rechecks_admin_and_version_after_validation(self):
        operator, actor = account("operator", "admin"), account("actor", "admin")
        operator_client, actor_client = browser(operator), browser(actor)
        original_is_valid = ConfigurationForm.is_valid

        for restore_role in (True, False):
            with self.subTest(visszaemelés=restore_role):
                validated, resume = Event(), Event()

                def pause_after_validation(form):
                    valid = original_is_valid(form)
                    if valid:
                        validated.set()
                        if not resume.wait(12):
                            raise TimeoutError("A konfigurációs mentés nem kapott folytatási jelet.")
                    return valid

                def save_configuration():
                    close_old_connections()
                    try:
                        return csrf_post(actor_client, CONFIGURATION, {"invite_hours": 13})
                    finally:
                        connection.close()

                with patch.object(ConfigurationForm, "is_valid", pause_after_validation):
                    with ThreadPoolExecutor(max_workers=1) as pool:
                        pending = pool.submit(save_configuration)
                        try:
                            self.assertTrue(validated.wait(12))
                            self.assertRedirects(csrf_post(operator_client, action(actor, "szerep"),
                                                           {"version": actor.version, "role": "user"}), LIST)
                            if restore_role:
                                self.assertRedirects(csrf_post(operator_client, action(actor, "szerep"),
                                                               {"version": actor.version + 1, "role": "admin"}), LIST)
                        finally:
                            resume.set()
                        self.assertEqual(pending.result(timeout=12).status_code, 403)

                self.assertEqual(Configuration.objects.get(pk=1).invite_hours, 24)
                actor.refresh_from_db()

        self.assertEqual(actor_client.get(CONFIGURATION).status_code, 403)
        self.assertRedirects(csrf_post(operator_client, CONFIGURATION, {"invite_hours": 13}), CONFIGURATION)
        self.assertEqual(Configuration.objects.get(pk=1).invite_hours, 13)

    def test_ac05_parallel_reset_consumption(self):
        admin, target = account("a", "admin"), account("b")
        self.assertEqual(csrf_post(browser(admin), action(target, "jelszo"), {"version": 1}).status_code, 302)
        link = captured_target(mail.outbox[-1]).path
        first, second = browser(), browser()
        def work(client):
            return csrf_post(client, link, dict.fromkeys(PASSWORDS, NEW_PASSWORD)).status_code
        self.assertEqual(self.race(lambda: work(first), lambda: work(second)), [302, 400])
        target.refresh_from_db()
        self.assertTrue(target.check_password(NEW_PASSWORD))
        self.assertEqual(target.session_version, 2)

    def test_ac10_parallel_profile_creation(self):
        target = account("parallel")
        first, second = browser(target), browser(target)
        def work(client, city):
            return csrf_post(client, PROFILE, PROFILE_A | {"city": city} | payload("00000000-00000001")).status_code
        self.assertEqual(self.race(lambda: work(first, "Első"), lambda: work(second, "Második")), [302, 409])
        self.assertEqual(FarmerProfile.objects.count(), 1)
        self.assertEqual(BankAccount.objects.count(), 1)


@override_settings(ROOT_URLCONF=__name__)
class DiagnosticsTest(TestCase):
    def test_ac01_missing_setup_code_correlates_without_exposing_code(self):
        marker = "szintetikus-telepítőkód-jel"
        client = Client(enforce_csrf_checks=True)
        with TemporaryDirectory() as tmp:
            log = Path(tmp) / "errors.jsonl"
            with override_settings(MAIR_SETUP_CODE="", MAIR_LOG_PATH=log):
                responses = (
                    client.get(SETUP),
                    csrf_post(client, SETUP, {"setup_code": marker}),
                )
                events = [json.loads(line) for line in log.read_text().splitlines()]

        self.assertEqual(len(events), len(responses))
        for response, event in zip(responses, events):
            self.assertContains(response, "A telepítői kód nincs beállítva")
            self.assertNotContains(response, marker)
            identifier = response.headers["X-Error-ID"]
            self.assertContains(response, f"<code>{identifier}</code>", html=True, count=1)
            self.assertEqual(event["id"], identifier)
            self.assertEqual(event["ok"], "hiányzó_telepítőkód")
            self.assertNotIn(marker, json.dumps(event, ensure_ascii=False))
        self.assertNotEqual(events[0]["id"], events[1]["id"])
        self.assertFalse(Account.objects.exists())

    def test_ac01_ac02_correlate_redact_rotate_and_fallback(self):
        Configuration.objects.get_or_create()
        admin, target = account("admin", "admin"), account("target")
        client, guest = browser(admin), browser()
        client.raise_request_exception = False
        token_marker = "synthetic-token-marker"
        console = StringIO()
        with TemporaryDirectory() as tmp, redirect_stderr(console):
            file = Path(tmp) / "errors.jsonl"
            with override_settings(MAIR_LOG_PATH=file):
                cases = [
                    (csrf_post(guest, LOGIN, {"email": "invalid", "password": "synthetic-password-marker"}), "űrlaphiba"),
                    (csrf_post(guest, LOGIN, {"email": target.email, "password": "wrong"}), "sikertelen_belépés"),
                    (guest.get(f"/meghivas/{token_marker}/"), "érvénytelen_link"),
                    (csrf_post(client, action(target, "szerep"), {"extra": "synthetic-form-marker"}), "érvénytelen_kérés"),
                    (browser(target).get(LIST), "tiltott"),
                    (client.get("/synthetic-path-marker/?secret=synthetic-query-marker"), "nem_található"),
                    (client.get(action(target, "szerep")), "tiltott_metódus"),
                    (csrf_post(client, action(target, "szerep"), {"version": 2, "role": "admin"}), "elavult_fiók"),
                    (client.post(action(target, "inaktivalas"), {}), "csrf"),
                    (client.get(PROFILE, HTTP_HOST="synthetic-host-marker.example.test"), "hibás_host"),
                    (client.get("/mesterséges-hiba/", HTTP_X_TEST="synthetic-header-marker",
                                HTTP_COOKIE="test=synthetic-cookie-marker"), "váratlan_hiba"),
                ]
                with patch("gazda.invitations.send_mail", side_effect=OSError(MESSAGE)):
                    cases.append((csrf_post(client, action(target, "jelszo"), {"version": 1}), "levélírás"))
                events = {entry["id"]: entry for entry in map(json.loads, file.read_text().splitlines())}
                for response, code in cases:
                    identifier = response["X-Error-ID"]
                    self.assertEqual(UUID(identifier).version, 4)
                    self.assertContains(response, identifier, status_code=response.status_code)
                    self.assertEqual(events[identifier]["ok"], code)
                    self.assertEqual(events[identifier]["http"], response.status_code)
                    self.assertNotIn(b"synthetic-", response.content)
                crash_entry = events[cases[-2][0]["X-Error-ID"]]
                self.assertEqual(crash_entry["verzió"], settings.MAIR_VERSION)
                self.assertEqual((crash_entry["modul"], crash_entry["függvény"], crash_entry["sor"]),
                                 (__name__, "crash", crash.__code__.co_firstlineno + 1))
                self.assertNotIn("synthetic-", file.read_text())
                self.assertEqual(file.stat().st_mode & 0o777, 0o600)
                handler = error_tracking.file_handler
                self.assertEqual((handler.maxBytes, handler.backupCount), (5 * 1024 * 1024, 3))
                with patch.object(handler, "maxBytes", 1):
                    for _ in range(5):
                        logging.getLogger("django.server").error(MESSAGE, extra={"status_code": 500})
                self.assertEqual(len(list(Path(tmp).glob("errors.jsonl.*"))), 3)
                for log in Path(tmp).glob("errors.jsonl*"):
                    self.assertEqual(log.stat().st_mode & 0o777, 0o600)
                    self.assertNotIn("synthetic-", log.read_text())
            with override_settings(MAIR_LOG_PATH=Path(tmp)):
                response = client.get("/synthetic-fallback-marker/")
                self.assertIn(response["X-Error-ID"], console.getvalue())
                self.assertIn("a hibanaplófájl nem írható", console.getvalue())
        self.assertNotIn("synthetic-", console.getvalue())
