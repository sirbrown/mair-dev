from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from urllib.parse import urlsplit

from django.conf import settings
from django.core import mail
from django.contrib.auth.hashers import identify_hasher
from django.db import IntegrityError, close_old_connections, connection, transaction
from django.test import Client, TestCase, TransactionTestCase, override_settings

from gazda.forms import SetupForm
from gazda.models import Account, FarmerProfile, Invitation, SetupReservation

SETUP = "/regisztracio/"
LOGIN = "/belepes/"
LOGOUT = "/kilepes/"
NEW_USER = "/felhasznalok/uj/"
PROFILE = "/profil/"
CONFIGURATION = "/adminisztracio/konfiguracio/"
CODE = "synthetic-setup-only"
PASSWORD = "Teszt321"
PROFILE_A = {
    "family_name": "Minta-Admin", "given_name": "Áron", "taxpayer_id": "01234567",
    "vat_code": "1", "county_code": "01", "country_code": "HU", "postal_code": "A-1",
    "city": "Próbahely", "address": "Szintetikus A út 1.", "tax_id": "0012345678",
}
PROFILE_U = {
    "family_name": "Minta-User", "given_name": "Éva", "taxpayer_id": "09876543",
    "vat_code": "5", "county_code": "02", "country_code": "AT", "postal_code": "A 1234567Z",
    "city": "Mintahely", "address": "Szintetikus U út 2.", "tax_id": "0098765432",
}


def account_data(email=" Admin@Example.Test ", **changes):
    return {"name": "  Minta fiók  ", "email": email, "password": PASSWORD,
            "confirm_password": PASSWORD} | changes


def csrf_post(client, url, data):
    return client.post(url, {"csrfmiddlewaretoken": client.cookies["csrftoken"].value} | data)


class JourneyTest(TestCase):
    def assert_redirect(self, response, url):
        self.assertRedirects(response, url, fetch_redirect_response=False)

    def make_accounts(self):
        return [
            Account.objects.create_user(email=email, name=name, password=PASSWORD, role=role)
            for email, name, role in (
                ("admin@example.test", "Minta Admin", Account.Role.ADMIN),
                ("user@example.test", "Minta User", Account.Role.USER),
            )
        ]

    @override_settings(MAIR_SETUP_CODE=CODE)
    def test_ac1_gate_and_rollback(self):
        client = Client(enforce_csrf_checks=True)
        for url in ("/", LOGIN, LOGOUT, PROFILE, NEW_USER, CONFIGURATION, "/meghivas/hibas/"):
            self.assert_redirect(client.get(url), SETUP)
            self.assert_redirect(client.post(url, {}), SETUP)
        self.assertContains(client.get(SETUP), "Első Admin fiók")
        self.assertEqual(client.get(SETUP, HTTP_HOST="outside.example.test").status_code, 400)
        data = account_data() | {"setup_code": CODE}
        self.assertEqual(client.post(SETUP, data).status_code, 403)
        with override_settings(MAIR_SETUP_CODE=""):
            self.assertContains(client.get(SETUP), "nincs beállítva")
            response = csrf_post(client, SETUP, data)
            self.assertContains(response, "nincs beállítva")
            self.assertNotContains(response, CODE)
        for changes in ({"setup_code": "HIBÁS KÓD"}, {"setup_code": ""}, {"name": "  "}):
            with self.subTest(changes=changes):
                response = csrf_post(client, SETUP, data | changes)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors)
                self.assertNotContains(response, PASSWORD)
                self.assertNotContains(response, "HIBÁS KÓD")
                self.assertFalse(Account.objects.exists())
                self.assertFalse(SetupReservation.objects.exists())
        with patch("gazda.views.create_account", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                csrf_post(client, SETUP, data)
        self.assertFalse(SetupReservation.objects.exists())
        self.assertFalse(Account.objects.exists())
        self.assert_redirect(csrf_post(client, SETUP, data), LOGIN)
        admin = Account.objects.get()
        self.assertEqual((admin.email, admin.name, admin.role), ("admin@example.test", "Minta fiók", "admin"))
        self.assertTrue(admin.check_password(PASSWORD))
        self.assertNotEqual(admin.password, PASSWORD)
        self.assertEqual(identify_hasher(admin.password).algorithm, "pbkdf2_sha256")
        self.assertFalse(admin.is_staff or admin.is_superuser)
        self.assertTrue(admin.is_active)
        self.assertEqual(client.get(SETUP).status_code, 404)
        self.assertEqual(csrf_post(client, SETUP, data).status_code, 404)
        self.assertEqual(Account.objects.count(), 1)
        self.assertEqual(mail.outbox, [])

    @override_settings(MAIR_SETUP_CODE=CODE)
    def test_ac2_both_forms_share_server_validation_and_create_fixed_roles(self):
        client = Client()
        bad = [
            ("name", ""), ("name", " "), ("name", "a" * 151), ("email", ""),
            ("email", "rossz-email"), ("email", "a" * 250 + "@example.test"),
            ("password", ""), ("confirm_password", ""), ("confirm_password", "Másik123"),
            ("password", "Ab12345"), ("password", "abcdefgh1"), ("password", "Abcdefgh"),
        ]
        setup_row = account_data(name="A" * 150) | {"setup_code": CODE}
        for field, value in bad:
            with self.subTest(field=field, value=value[:12]):
                attempted = setup_row | {field: value}
                if field == "password":
                    attempted["confirm_password"] = value
                response = client.post(SETUP, attempted)
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
                self.assertFalse(Account.objects.exists())
        self.assertEqual(client.post(SETUP, setup_row | {"role": "admin"}).status_code, 400)
        self.assertFalse(Account.objects.exists())
        self.assert_redirect(client.post(SETUP, setup_row), LOGIN)
        client.force_login(Account.objects.get())
        invite_row = {"name": "  Minta fiók  ", "email": " User@Example.Test "}
        for field, value in bad[:6]:
            with self.subTest(field=field, value=value[:12]):
                response = client.post(NEW_USER, invite_row | {field: value})
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
                self.assertEqual(Account.objects.count(), 1)
        self.assertEqual(client.post(NEW_USER, invite_row | {"role": "admin"}).status_code, 400)
        self.assertEqual(Account.objects.count(), 1)
        self.assert_redirect(client.post(NEW_USER, invite_row), NEW_USER)
        self.assertContains(client.get(NEW_USER), "helyi levélbefogóba került")
        self.assertEqual(Account.objects.count(), 1)
        self.assertEqual(client.session["_auth_user_id"], str(Account.objects.get(role="admin").pk))
        self.assertEqual(len(mail.outbox), 1)
        target = urlsplit(mail.outbox[0].body.strip().splitlines()[-1]).path
        recipient = Client()
        passwords = {"password": PASSWORD, "confirm_password": PASSWORD}
        for field, value in bad[6:]:
            with self.subTest(field=field, value=value[:12]):
                attempted = passwords | {field: value}
                if field == "password":
                    attempted["confirm_password"] = value
                response = recipient.post(target, attempted)
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
                self.assertEqual(Account.objects.count(), 1)
                self.assertEqual(Invitation.objects.count(), 1)
        self.assert_redirect(recipient.post(target, passwords), "/")
        user = Account.objects.get(role="user")
        self.assertTrue(user.is_active and user.check_password(PASSWORD))
        self.assertEqual(user.email, "user@example.test")
        self.assertContains(client.post(NEW_USER, invite_row | {"email": " ADMIN@EXAMPLE.TEST "}), "már használatban")
        self.assertEqual(Account.objects.count(), 2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Account(email="ADMIN@EXAMPLE.TEST", name="Másolat", role="user").save()
        visitor = Client()
        visitor.force_login(user)
        self.assertEqual(visitor.get(NEW_USER).status_code, 403)
        self.assertEqual(visitor.post(NEW_USER, account_data("new@example.test")).status_code, 403)
        self.assertEqual(Account.objects.count(), 2)

    def test_ac3_access_login_csrf_logout_and_session_replay(self):
        self.make_accounts()
        for email in (" ADMIN@EXAMPLE.TEST ", "user@example.test"):
            with self.subTest(email=email):
                client = Client(enforce_csrf_checks=True)
                self.assert_redirect(client.get("/"), LOGIN)
                self.assertEqual(client.get("/statisztika/").status_code, 404)
                for url in (PROFILE, NEW_USER, LOGOUT):
                    self.assert_redirect(client.get(url), LOGIN)
                    self.assert_redirect(client.post(url, PROFILE_A), LOGIN)
                self.assertContains(client.get(LOGIN), "Belépés")
                creds = {"email": email, "password": PASSWORD}
                self.assertEqual(client.post(LOGIN, creds).status_code, 403)
                invalid = csrf_post(client, LOGIN, creds | {"password": "Wrong123"})
                self.assertContains(invalid, "e-mail-cím vagy jelszó hibás")
                self.assertNotContains(invalid, "Wrong123")
                self.assertNotIn("_auth_user_id", client.session)
                self.assert_redirect(csrf_post(client, LOGIN, creds), PROFILE)
                self.assert_redirect(client.get("/"), PROFILE)
                self.assertIn("no-store", client.get(PROFILE)["Cache-Control"])
                self.assertEqual(client.post(PROFILE, PROFILE_A).status_code, 403)
                self.assertEqual(client.post(NEW_USER, account_data()).status_code, 403)
                self.assertEqual(client.get(LOGOUT).status_code, 405)
                self.assertEqual(client.post(LOGOUT).status_code, 403)
                self.assertIn("_auth_user_id", client.session)
                old_cookie = client.cookies[settings.SESSION_COOKIE_NAME].value
                self.assert_redirect(csrf_post(client, LOGOUT, {}), LOGIN)
                client.cookies[settings.SESSION_COOKIE_NAME] = old_cookie
                self.assert_redirect(client.get(PROFILE), LOGIN)
        self.assertFalse(FarmerProfile.objects.exists())
        self.assertEqual(Account.objects.count(), 2)

    def test_ac4_postal_code_rejects_nonbreaking_space_without_saving(self):
        admin, _ = self.make_accounts()
        client = Client(enforce_csrf_checks=True)
        client.force_login(admin)
        client.get(PROFILE)

        invalid = csrf_post(client, PROFILE, PROFILE_A | {"postal_code": "A\u00a01"})
        self.assertFalse(FarmerProfile.objects.exists())
        self.assertEqual(invalid.status_code, 200)
        self.assertFormError(
            invalid.context["form"], "postal_code",
            "3–10 karakter; nagybetűvel vagy számjeggyel kezdődjön és végződjön. "
            "Középen szóköz vagy kötőjel is lehet.",
        )

        self.assert_redirect(csrf_post(client, PROFILE, PROFILE_A | {"postal_code": "A 1"}), PROFILE)
        self.assertEqual(FarmerProfile.objects.get(owner=admin).postal_code, "A 1")

    def test_ac4_required_bounds_read_only_and_persistence(self):
        admin, user = self.make_accounts()
        client = Client()
        client.force_login(admin)
        invalid_cases = {
            "family_name": ["  ", "a" * 51], "given_name": ["\t ", "a" * 51],
            "taxpayer_id": ["1" * 7, "1" * 9, "１２３４５６７８", "1234567x", "01234567\n"],
            "vat_code": ["0", "6", "11", "١"], "county_code": ["1", "001", "0a"],
            "country_code": ["H", "HUN", "Hu", "H1", " H"],
            "postal_code": ["A1", "ABCDEFGHIJK", "-1A", "A1-", "Ab1", "A_1"],
            "city": ["  ", "a" * 256], "address": ["\t ", "a" * 256],
            "tax_id": ["1" * 9, "1" * 11, "123456789A", "１２３４５６７８９０"],
        }
        for field in PROFILE_A:
            for value in [None, ""] + invalid_cases[field]:
                with self.subTest(field=field, value=str(value)[:12]):
                    data = PROFILE_A | {field: value} if value is not None else {
                        k: v for k, v in PROFILE_A.items() if k != field
                    }
                    response = client.post(PROFILE, data)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(field, response.context["form"].errors)
                    self.assertFalse(FarmerProfile.objects.exists())
        self.assert_redirect(client.post(PROFILE, PROFILE_A), PROFILE)
        self.assertEqual(client.post(PROFILE, PROFILE_U).status_code, 409)
        self.assert_redirect(client.post(LOGOUT), LOGIN)
        self.assert_redirect(client.post(LOGIN, {"email": admin.email, "password": PASSWORD}), PROFILE)
        response = client.get(PROFILE)
        for value in PROFILE_A.values():
            self.assertContains(response, value)
        self.assertNotContains(response, "Profil mentése")
        self.assertEqual(FarmerProfile.objects.values(*PROFILE_A).get(owner=admin), PROFILE_A)
        client.force_login(user)
        bounds = PROFILE_U | {"family_name": "Á" * 50, "given_name": "E" * 50,
                              "city": "B" * 255, "address": "<b>" + "C" * 252}
        self.assert_redirect(client.post(PROFILE, bounds), PROFILE)
        self.assertEqual(FarmerProfile.objects.values(*bounds).get(owner=user), bounds)
        self.assertContains(client.get(PROFILE), "&lt;b&gt;" + "C" * 252)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FarmerProfile.objects.create(owner=admin, **PROFILE_U)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FarmerProfile.objects.create(owner=None, **PROFILE_U)

    def test_ac5_bidirectional_isolation(self):
        admin, user = self.make_accounts()
        a_client, u_client = Client(enforce_csrf_checks=True), Client(enforce_csrf_checks=True)
        a_client.force_login(admin)
        u_client.force_login(user)
        a_client.get(PROFILE)
        self.assert_redirect(csrf_post(a_client, PROFILE, PROFILE_A), PROFILE)
        first = u_client.get(PROFILE + f"?owner={admin.pk}")
        self.assertNotContains(first, "Profil mentése", status_code=400)
        self.assertNotContains(first, PROFILE_A["family_name"], status_code=400)
        self.assertNotContains(first, PROFILE_A["tax_id"], status_code=400)
        self.assertContains(u_client.get(PROFILE), "Profil mentése")
        self.assertEqual(csrf_post(u_client, PROFILE, PROFILE_U | {"owner_id": admin.pk}).status_code, 400)
        self.assertEqual(FarmerProfile.objects.count(), 1)
        self.assert_redirect(csrf_post(u_client, PROFILE, PROFILE_U), PROFILE)
        for client, own, other, own_data, foreign_data in (
            (a_client, admin, user, PROFILE_A, PROFILE_U),
            (u_client, user, admin, PROFILE_U, PROFILE_A),
        ):
            with self.subTest(role=own.role):
                foreign = FarmerProfile.objects.get(owner=other)
                guessed = f"{PROFILE}{foreign.pk}/"
                for response in (client.get(guessed), csrf_post(client, guessed, own_data)):
                    self.assertNotContains(response, foreign_data["family_name"], status_code=404)
                    self.assertNotContains(response, foreign_data["tax_id"], status_code=404)
                query = f"{PROFILE}?id={foreign.pk}&owner_id={other.pk}"
                response = client.get(query)
                self.assertNotContains(response, own_data["family_name"], status_code=400)
                self.assertNotContains(response, foreign_data["family_name"], status_code=400)
                self.assertNotContains(response, foreign_data["tax_id"], status_code=400)
                conflict = csrf_post(client, query, foreign_data | {"city": "Átírás"})
                self.assertNotContains(conflict, foreign_data["family_name"], status_code=400)
                for forged in ({"owner": other.pk}, {"owner_id": other.pk}, {"role": "admin"}):
                    rejected = csrf_post(client, PROFILE, foreign_data | forged)
                    self.assertNotContains(rejected, foreign_data["family_name"], status_code=400)
                    self.assertNotContains(rejected, foreign_data["tax_id"], status_code=400)
        self.assertEqual(FarmerProfile.objects.count(), 2)
        self.assertEqual(FarmerProfile.objects.values(*PROFILE_A).get(owner=admin), PROFILE_A)
        self.assertEqual(FarmerProfile.objects.values(*PROFILE_U).get(owner=user), PROFILE_U)


@override_settings(MAIR_SETUP_CODE=CODE)
class SetupRaceTest(TransactionTestCase):
    def test_ac1_parallel_valid_requests_on_file_sqlite(self):
        self.assertTrue(str(connection.settings_dict["NAME"]).endswith(".sqlite3"))
        ready = Barrier(2, timeout=15)
        original = SetupForm.is_valid

        def synchronize(form):
            valid = original(form)
            if valid:
                ready.wait()
            return valid

        def submit(number):
            try:
                client = Client(enforce_csrf_checks=True)
                client.get(SETUP)
                data = account_data(f"parallel{number}@example.test") | {"setup_code": CODE}
                return csrf_post(client, SETUP, data).status_code
            finally:
                close_old_connections()

        with patch.object(SetupForm, "is_valid", synchronize), ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(submit, (1, 2))), [302, 404])
        self.assertEqual(SetupReservation.objects.count(), 1)
        self.assertEqual(Account.objects.count(), 1)
        self.assertEqual(Account.objects.get().role, "admin")
        with self.assertRaises(IntegrityError), transaction.atomic():
            SetupReservation.objects.create(singleton=2)
        connection.close()
        self.assertEqual(Client().get(SETUP).status_code, 404)
        self.assertEqual(Client().post(SETUP, account_data() | {"setup_code": CODE}).status_code, 404)
