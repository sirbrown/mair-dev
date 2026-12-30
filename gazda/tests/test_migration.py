"""Rehearse the additive upgrade on a copy of a synthetic MAIR-001 database."""

from pathlib import Path
import os
import secrets
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from textwrap import dedent

from django.conf import settings
from django.test import SimpleTestCase


class InvitationMigrationTest(SimpleTestCase):
    def test_ac7_upgrade_copy_preserves_existing_login_and_profiles(self):
        def manage(env, *args):
            result = subprocess.run(
                [sys.executable, "manage.py", *args], cwd=settings.BASE_DIR,
                env=env, capture_output=True, text=True, timeout=60, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout.strip()

        with TemporaryDirectory(prefix="mair-002-upgrade-") as directory:
            root = Path(directory)
            original = root / "before.sqlite3"
            copied = root / "copy.sqlite3"
            env = os.environ | {
                "MAIR_DB_PATH": str(original), "MAIR_MAIL_PATH": str(root / "capture"),
                "MAIR_SECRET_KEY": secrets.token_urlsafe(48),
                "MAIR_SETUP_CODE": secrets.token_urlsafe(24),
                "MAIR_LOG_PATH": str(root / "errors.jsonl"),
            }
            manage(env, "migrate", "gazda", "0001", "--noinput", "--verbosity", "0")
            manage(env, "migrate", "sessions", "--noinput", "--verbosity", "0")
            manage(env, "shell", "--verbosity", "0", "-c", dedent("""
                from django.db import connection
                from django.db.migrations.executor import MigrationExecutor
                from django.contrib.auth.hashers import make_password
                apps = MigrationExecutor(connection).loader.project_state([("gazda", "0001_initial")]).apps
                Account, FarmerProfile = (apps.get_model("gazda", name) for name in ("Account", "FarmerProfile"))
                from gazda.tests.test_journey import PROFILE_A, PROFILE_U, PASSWORD

                for role, profile in (("admin", PROFILE_A), ("user", PROFILE_U)):
                    account = Account.objects.create(
                        email=f"{role}@migration.example.test", name=f"Minta {role}",
                        password=make_password(PASSWORD), role=role,
                    )
                    FarmerProfile.objects.create(owner=account, **profile)
            """))
            snapshot = dedent("""
                import json
                from django.db import connection
                from django.db.migrations.executor import MigrationExecutor
                old_apps = MigrationExecutor(connection).loader.project_state([("gazda", "0001_initial")]).apps
                result = []
                for name in ("Account", "FarmerProfile"):
                    model = old_apps.get_model("gazda", name)
                    result.append(list(model.objects.order_by("pk").values()))
                print(json.dumps(result, default=str))
            """)
            before = manage(env, "shell", "--verbosity", "0", "-c", snapshot)
            shutil.copyfile(original, copied)
            upgrades = env | {"MAIR_DB_PATH": str(copied)}
            manage(upgrades, "migrate", "--noinput", "--verbosity", "0")
            self.assertTrue(
                manage(upgrades, "shell", "--verbosity", "0", "-c", snapshot) == before,
                "A MAIR-001 szintetikus fiók- és profilrekordjai megváltoztak.",
            )
            manage(upgrades, "shell", "--verbosity", "0", "-c", dedent("""
                from django.test import Client
                from gazda.models import Configuration, Invitation
                from gazda.tests.test_journey import LOGIN, PROFILE, PROFILE_A, PROFILE_U, PASSWORD

                assert Configuration.objects.values_list("invite_hours", flat=True).get() == 24
                assert not Invitation.objects.exists()
                for role, own, other in (("admin", PROFILE_A, PROFILE_U), ("user", PROFILE_U, PROFILE_A)):
                    client = Client(HTTP_HOST="127.0.0.1")
                    assert client.post(LOGIN, {
                        "email": f"{role}@migration.example.test", "password": PASSWORD,
                    }).headers["Location"] == PROFILE
                    page = client.get(PROFILE)
                    assert page.status_code == 200 and own["family_name"] in page.content.decode()
                    assert other["family_name"] not in page.content.decode()
            """))
            self.assertFalse((root / "capture").exists())

    def test_mair004_ac11_b6c8b5d_upgrade_and_rollback_copy(self):
        def run(root, env, *args):
            result = subprocess.run([sys.executable, "manage.py", *args], cwd=root,
                                    env=env, capture_output=True, timeout=60, check=False)
            self.assertEqual(result.returncode, 0, f"Sikertelen próba: {args[:2]} (részletek nélkül)")
            return result.stdout.strip()

        with TemporaryDirectory(prefix="mair-004-upgrade-") as directory:
            tmp = Path(directory)
            old_code = tmp / "old-code"
            old_code.mkdir()
            # A korábbi alkalmazáskód is ténylegesen fut, nem csak a migrációt imitáljuk.
            import io
            import tarfile
            archive = subprocess.check_output(
                ["git", "archive", "b6c8b5d420eaf8d040764a624515b4956919c93c", "gazda", "mair", "manage.py"],
                cwd=settings.BASE_DIR,
            )
            with tarfile.open(fileobj=io.BytesIO(archive)) as source:
                source.extractall(old_code, filter="data")
            env = os.environ | {
                "MAIR_DB_PATH": str(tmp / "before.sqlite3"),
                "MAIR_MAIL_PATH": str(tmp / "mail"),
                "MAIR_LOG_PATH": str(tmp / "errors.jsonl"),
                "MAIR_SECRET_KEY": secrets.token_urlsafe(48),
                "MAIR_SETUP_CODE": secrets.token_urlsafe(24),
            }
            run(old_code, env, "migrate", "--noinput", "--verbosity", "0")
            run(old_code, env, "shell", "--verbosity", "0", "-c", dedent("""
                from gazda.invitations import issue_invitation
                from gazda.models import Account, FarmerProfile, SetupReservation
                from gazda.tests.test_journey import PROFILE_A, PASSWORD
                from django.test import Client, RequestFactory
                setup = SetupReservation.objects.create()
                admin = Account.objects.create_user("legacy@example.test", "Minta", PASSWORD, role="admin")
                FarmerProfile.objects.create(owner=admin, **PROFILE_A)
                issue_invitation(RequestFactory().get("/", HTTP_HOST="127.0.0.1"),
                                 email="legacy-invite@example.test", name="Minta meghívott")
                client = Client(HTTP_HOST="127.0.0.1")
                assert client.login(email=admin.email, password=PASSWORD)
            """))
            snapshot = Path(env["MAIR_DB_PATH"]).read_bytes()
            upgraded = tmp / "upgrade.sqlite3"
            upgraded.write_bytes(snapshot)
            recovered = tmp / "rollback.sqlite3"
            recovered.write_bytes(snapshot)
            upgraded_env = env | {"MAIR_DB_PATH": str(upgraded)}
            run(settings.BASE_DIR, upgraded_env, "migrate", "--noinput", "--verbosity", "0")
            checks = dedent("""
                from django.test import Client
                from django.contrib.sessions.models import Session
                from gazda.invitations import signer
                from gazda.models import Account, Invitation, SetupReservation
                from gazda.tests.test_journey import PROFILE_A, PASSWORD
                account = Account.objects.get(email="legacy@example.test")
                profile = account.farmer_profile
                assert all(getattr(profile, field) == value for field, value in PROFILE_A.items())
                assert SetupReservation.objects.exists()
                invitation = Invitation.objects.get(email="legacy-invite@example.test")
                target = "/meghivas/" + signer().sign(invitation.pk.hex) + "/"
                client = Client(HTTP_HOST="127.0.0.1")
                assert client.get(target).status_code == 200
                saved = Client(HTTP_HOST="127.0.0.1")
                saved.cookies["sessionid"] = Session.objects.get().session_key
                assert saved.get("/profil/").status_code == 200
                assert saved.login(email=account.email, password=PASSWORD)
            """)
            run(settings.BASE_DIR, upgraded_env, "shell", "--verbosity", "0", "-c", checks + dedent("""
                from gazda.profile_fields import OPTIONAL_FIELDS
                assert invitation.purpose == Invitation.Purpose.NEW and invitation.account_id is None
                assert account.version == account.session_version == profile.version == 1
                assert all(getattr(profile, field) == "" for field in OPTIONAL_FIELDS)
                response = client.post(target, {"password": PASSWORD, "confirm_password": PASSWORD})
                assert response.status_code == 302 and Account.objects.get(email=invitation.email).role == "user"
            """))
            run(old_code, env | {"MAIR_DB_PATH": str(recovered)}, "shell", "--verbosity", "0", "-c", checks)
            self.assertEqual(Path(env["MAIR_DB_PATH"]).read_bytes(), snapshot)
