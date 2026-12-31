#!/usr/bin/env bash
# Elszigetelt migráció és visszaállítás; csak szintetikus fiókkal.
set -euo pipefail
umask 077
cd -- "$(dirname -- "$0")/.."
sandbox="$(mktemp -d)"
trap 'rm -rf -- "$sandbox"' EXIT
export MAIR_MAIL_PATH="$sandbox/mail" MAIR_LOG_PATH="$sandbox/errors.jsonl"
export MAIR_SECRET_KEY="$(python -c 'from secrets import token_urlsafe; print(token_urlsafe(48))')"
export MAIR_SETUP_CODE="$(python -c 'from secrets import token_urlsafe; print(token_urlsafe(24))')"
mkdir "$sandbox/old"
git archive f9d5a67 gazda mair manage.py | tar -xf - -C "$sandbox/old"
export MAIR_DB_PATH="$sandbox/new.sqlite3"
python manage.py migrate --noinput --verbosity 0
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py shell --verbosity 0 -c 'from gazda.models import Invoice, InvoiceItem, InvoiceArchive, Partner; assert not any(m.objects.exists() for m in (Invoice, InvoiceItem, InvoiceArchive, Partner))'
echo 'Üres SQLite: a migráció és a sémaellenőrzés sikerült.'

export MAIR_DB_PATH="$sandbox/existing.sqlite3"
seed='
from gazda.models import Account, FarmerProfile
u=Account.objects.create_user(email="minta@example.test", name="Minta Admin", password="MintaJelszo005", role="admin")
FarmerProfile.objects.create(owner=u, family_name="Minta", given_name="Teszt", taxpayer_id="00001001",
vat_code="1", county_code="01", country_code="HU", postal_code="1111", city="Mintahely",
address="Minta cím 1.", tax_id="0012345678")
'
verify='
from gazda.models import Account, FarmerProfile
from django.test import Client
client=Client(HTTP_HOST="127.0.0.1")
u=Account.objects.get(email="minta@example.test")
assert u.role == "admin" and u.is_active and u.check_password("MintaJelszo005")
assert FarmerProfile.objects.get(owner=u).taxpayer_id == "00001001"
assert client.post("/belepes/", {"email": u.email, "password": "MintaJelszo005"}).status_code == 302
assert client.get("/profil/").status_code == 200
'
(
  cd "$sandbox/old"
  python manage.py migrate --noinput --verbosity 0
  python manage.py shell --verbosity 0 -c "$seed"
  python manage.py shell --verbosity 0 -c "$verify"
)
python - <<'PY'
import os
from pathlib import Path
import sqlite3

source = Path(os.environ["MAIR_DB_PATH"])
with sqlite3.connect(source) as db, sqlite3.connect(source.with_name("backup.sqlite3")) as backup:
    db.backup(backup)
PY
python manage.py migrate --noinput --verbosity 0
python - <<'PY'
import os
from pathlib import Path
import sqlite3

source = Path(os.environ["MAIR_DB_PATH"])
with sqlite3.connect(source) as db, sqlite3.connect(source.with_name("backup.sqlite3")) as backup:
    for table in ("gazda_account", "gazda_farmerprofile"):
        sql = "SELECT * FROM " + table
        assert db.execute(sql).fetchall() == backup.execute(sql).fetchall()
    assert db.execute("SELECT count(*) FROM gazda_invoice").fetchone() == (0,)
PY
python manage.py shell --verbosity 0 -c "$verify"
echo 'f9d5a67 SQLite → új séma: fiók és profil mezőről mezőre változatlan; belépés sikerült.'
cp -- "$sandbox/backup.sqlite3" "$sandbox/restored.sqlite3"
(
  cd "$sandbox/old"
  export MAIR_DB_PATH="$sandbox/restored.sqlite3"
  python manage.py check
  python manage.py shell --verbosity 0 -c "$verify"
)
test ! -e "$MAIR_MAIL_PATH"
echo 'Visszaállítás: frissítés előtti másolat + f9d5a67 kód; belépés és profil sikerült, visszamigrálás nélkül.'
