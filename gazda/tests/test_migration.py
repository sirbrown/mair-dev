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
            }
            manage(env, "migrate", "gazda", "0001", "--noinput", "--verbosity", "0")
            manage(env, "migrate", "sessions", "--noinput", "--verbosity", "0")
            manage(env, "shell", "--verbosity", "0", "-c", dedent("""
                from gazda.models import Account, FarmerProfile
                from gazda.tests.test_journey import PROFILE_A, PROFILE_U, PASSWORD

                for role, profile in (("admin", PROFILE_A), ("user", PROFILE_U)):
                    account = Account.objects.create_user(
                        f"{role}@migration.example.test", f"Minta {role}", PASSWORD, role=role
                    )
                    FarmerProfile.objects.create(owner=account, **profile)
            """))
            snapshot = dedent("""
                import json
                from gazda.models import Account, FarmerProfile
                print(json.dumps([
                    list(Account.objects.order_by("pk").values()),
                    list(FarmerProfile.objects.order_by("pk").values()),
                ], default=str))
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
