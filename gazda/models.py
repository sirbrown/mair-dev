import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils.crypto import salted_hmac
from django.db.models.functions import Lower

from .profile_fields import OPTIONAL_FIELDS
from .invoice_schema import HEADER, ITEM, PARTNER


class AccountManager(BaseUserManager):
    use_in_migrations = True

    def get_by_natural_key(self, email):
        return super().get_by_natural_key(email.strip().lower())

    def create_user(self, email, name, password, *, role):
        account = self.model(email=email.strip().lower(), name=name, role=role)
        account.set_password(password)
        account.save(using=self._db)
        return account


class Account(AbstractBaseUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        USER = "user", "User"

    email = models.EmailField(unique=True)
    name = models.CharField(max_length=150)
    role = models.CharField(max_length=5, choices=Role.choices)
    is_active = models.BooleanField(default=True)
    version = models.PositiveBigIntegerField(default=1)
    session_version = models.PositiveBigIntegerField(default=1)
    is_superuser = False
    is_staff = False
    USERNAME_FIELD = "email"
    objects = AccountManager()

    def _get_session_auth_hash(self, secret=None):
        if self.session_version == 1:
            return super()._get_session_auth_hash(secret=secret)
        return salted_hmac(
            "gazda.Account.session", f"{self.password}:{self.session_version}",
            secret=secret, algorithm="sha256",
        ).hexdigest()

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="account_email_case_insensitive"),
            models.CheckConstraint(
                condition=models.Q(role__in=["admin", "user"]), name="account_valid_role"
            ),
        ]


class SetupReservation(models.Model):
    singleton = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(singleton=1), name="setup_only_one_slot"),
        ]


class FarmerProfile(models.Model):
    owner = models.OneToOneField(Account, on_delete=models.CASCADE, related_name="farmer_profile")
    family_name = models.CharField(max_length=50)
    given_name = models.CharField(max_length=50)
    taxpayer_id = models.CharField(max_length=8)
    vat_code = models.CharField(max_length=1)
    county_code = models.CharField(max_length=2)
    country_code = models.CharField(max_length=2)
    postal_code = models.CharField(max_length=10)
    city = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    tax_id = models.CharField(max_length=10)
    version = models.PositiveBigIntegerField(default=1)


for field_name, (_, length) in OPTIONAL_FIELDS.items():
    FarmerProfile.add_to_class(field_name, models.CharField(max_length=length, blank=True, default=""))


class BankAccount(models.Model):
    profile = models.ForeignKey(FarmerProfile, on_delete=models.CASCADE, related_name="bank_accounts")
    position = models.PositiveIntegerField()
    number = models.CharField(max_length=34)

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["profile", "position"], name="bank_profile_position"),
        ]


def setup_finished():
    return SetupReservation.objects.exists() or Account.objects.exists()


class Configuration(models.Model):
    singleton = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    invite_hours = models.PositiveIntegerField(default=24)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(singleton=1), name="configuration_only_one_row"),
            models.CheckConstraint(
                condition=models.Q(invite_hours__range=(1, 2147483647)), name="configuration_invite_hours_range"
            ),
        ]


class Invitation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=150)
    issued_at = models.DateTimeField()
    invite_hours = models.PositiveIntegerField()
    class Purpose(models.TextChoices):
        NEW = "new", "Új fiók"
        RESET = "reset", "Jelszó-visszaállítás"
        REACTIVATE = "reactivate", "Reaktiválás"

    purpose = models.CharField(max_length=10, choices=Purpose.choices, default=Purpose.NEW)
    account = models.ForeignKey(Account, null=True, on_delete=models.CASCADE)
    account_version = models.PositiveBigIntegerField(null=True)


# A számértékek kanonikus decimális szövegek: SQLite REAL nem veszteségmentes.


def _invoice_columns(model, columns):
    types = {"date": models.DateField, "flag": models.BooleanField}
    for column in columns:
        field = types.get(column.kind, models.TextField)
        model.add_to_class(column.key, field(column.label, null=not column.required,
                                            blank=not column.required))


class InvoiceArchive(models.Model):
    profile = models.ForeignKey(FarmerProfile, on_delete=models.CASCADE)
    filename = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    size = models.PositiveIntegerField()
    content = models.BinaryField()

    class Meta:
        indexes = [models.Index(fields=["profile", "uploaded_at", "id"], name="archive_profile_time")]


class Invoice(models.Model):
    profile = models.ForeignKey(FarmerProfile, on_delete=models.CASCADE)
    isDeleted = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["profile", "invoice_number", "seller_taxpayer"],
                                    name="invoice_profile_business_key"),
        ]
        indexes = [models.Index(fields=["profile", "isDeleted", "issued", "id"], name="invoice_profile_issued")]


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["invoice", "line_number"], name="invoice_item_number"),
        ]


class Partner(models.Model):
    profile = models.ForeignKey(FarmerProfile, on_delete=models.CASCADE)
    manual = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["profile", "seller_taxpayer"], name="partner_profile_taxpayer"),
        ]


_invoice_columns(Invoice, HEADER)
_invoice_columns(InvoiceItem, ITEM)
_invoice_columns(Partner, PARTNER)
