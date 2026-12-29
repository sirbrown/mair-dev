import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower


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
    is_superuser = False
    is_staff = False
    USERNAME_FIELD = "email"
    objects = AccountManager()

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
