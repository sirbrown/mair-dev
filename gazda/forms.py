from copy import deepcopy
import re

from django import forms
from django.core.validators import RegexValidator

from .profile_fields import OPTIONAL_FIELDS


def text(label, *, limit, autocomplete=None, hint=None, numeric=False, pattern=None):
    attrs = {}
    if autocomplete:
        attrs["autocomplete"] = autocomplete
    if numeric:
        attrs["inputmode"] = "numeric"
    if pattern:
        return forms.RegexField(
            label=label, regex=pattern, max_length=limit, strip=False, help_text=hint,
            widget=forms.TextInput(attrs=attrs),
            error_messages={"invalid": hint},
        )
    return forms.CharField(
        label=label, max_length=limit, widget=forms.TextInput(attrs=attrs), help_text=hint
    )


def password_field(label, autocomplete, **kwargs):
    return forms.CharField(
        label=label, strip=False, widget=forms.PasswordInput(attrs={"autocomplete": autocomplete}),
        **kwargs,
    )


class NormalizedEmailField(forms.EmailField):
    def to_python(self, value):
        return super().to_python(value).lower()


class InvitationForm(forms.Form):
    name = text("Név", limit=150, autocomplete="section-account name")
    email = NormalizedEmailField(
        label="E-mail-cím", max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "section-account email"}),
    )


class FirstPasswordForm(forms.Form):
    password = password_field(
        "Jelszó", "new-password", min_length=8,
        help_text="Legalább 8 karakter, egy nagybetűvel és egy számmal.",
    )
    confirm_password = password_field("Jelszó újra", "new-password")

    def clean_password(self):
        value = self.cleaned_data["password"]
        if not any(char.isupper() for char in value) or not any(char.isdecimal() for char in value):
            raise forms.ValidationError("A jelszóban legyen legalább egy nagybetű és egy szám.")
        return value

    def clean(self):
        values = super().clean()
        if "password" in values and "confirm_password" in values:
            if values["password"] != values["confirm_password"]:
                self.add_error("confirm_password", "A két jelszó nem egyezik.")
        return values


class StrictIntegerField(forms.IntegerField):
    def to_python(self, value):
        if value not in self.empty_values and not re.fullmatch(r"[+-]?[0-9]+", str(value).strip()):
            raise forms.ValidationError(self.error_messages["invalid"], code="invalid")
        return super().to_python(value)


class ConfigurationForm(forms.Form):
    invite_hours = StrictIntegerField(
        label="Jelszóbeállító link érvényessége (óra)", min_value=1, max_value=2147483647,
        help_text="A módosítás csak az új regisztrációk és Admin-meghívások linkjeire vonatkozik.",
        widget=forms.NumberInput(attrs={"step": 1}),
    )


class SetupForm(InvitationForm, FirstPasswordForm):
    setup_code = password_field("Telepítői kód", "off")
    field_order = ["setup_code", "name", "email", "password", "confirm_password"]


class LoginForm(forms.Form):
    email = NormalizedEmailField(
        label="E-mail-cím", max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "username"}),
    )
    password = password_field("Jelszó", "current-password")


TAXPAYER_PATTERN = r"\A[0-9]{8}\Z"
VAT_PATTERN = r"\A[1-5]\Z"
COUNTY_PATTERN = r"\A[0-9]{2}\Z"
COUNTRY_PATTERN = r"\A[A-Z]{2}\Z"
POSTAL_PATTERN = r"\A[A-Z0-9][A-Z0-9 \t\n\r-]{1,8}[A-Z0-9]\Z"


class ProfileForm(forms.Form):
    family_name = text("Vezetéknév", limit=50, autocomplete="family-name")
    given_name = text("Keresztnév", limit=50, autocomplete="given-name")
    taxpayer_id = text("Törzsszám", limit=8, numeric=True, pattern=TAXPAYER_PATTERN,
                       hint="Pontosan 8 számjegy.")
    vat_code = text("ÁFA-kód", limit=1, numeric=True, pattern=VAT_PATTERN,
                    hint="Egy számjegy 1 és 5 között.")
    county_code = text("Megyekód", limit=2, numeric=True, pattern=COUNTY_PATTERN,
                       hint="Pontosan 2 számjegy.")
    country_code = text("Országkód", limit=2, autocomplete="country", pattern=COUNTRY_PATTERN,
                        hint="Két nagybetű, például HU.")
    # XSD \s means space, tab, LF, and CR, not Python's Unicode whitespace.
    postal_code = text("Irányítószám", limit=10, autocomplete="postal-code",
                       pattern=POSTAL_PATTERN,
                       hint="3–10 karakter; nagybetűvel vagy számjeggyel kezdődjön és végződjön. Középen szóköz vagy kötőjel is lehet.")
    city = text("Település", limit=255, autocomplete="address-level2")
    address = text("Többi címadat", limit=255, autocomplete="street-address",
                   hint="Például közterület, házszám, emelet, ajtó.")
    tax_id = text("Adóazonosító jel", limit=10, numeric=True, pattern=r"\A[0-9]{10}\Z",
                  hint="Pontosan 10 számjegy.")

    def groups(self):
        return [
            ("Név", [self["family_name"], self["given_name"]]),
            ("Adószám", [self["taxpayer_id"], self["vat_code"], self["county_code"]]),
            ("Lakcím", [self["country_code"], self["postal_code"], self["city"], self["address"]]),
            ("Adóazonosító", [self["tax_id"]]),
            ("Telephely (opcionális)", [self[name] for name in OPTIONAL_FIELDS if name.startswith("site_")]),
            ("Egyéb azonosítók (opcionális)", [self[name] for name in OPTIONAL_FIELDS if not name.startswith("site_")]),
        ]


class AccountActionForm(forms.Form):
    version = StrictIntegerField(min_value=1, max_value=9223372036854775807, widget=forms.HiddenInput)


class RoleForm(AccountActionForm):
    role = forms.ChoiceField(label="Új szerep", choices=[("admin", "Admin"), ("user", "User")])


class DeleteAccountForm(forms.Form):
    confirmation = forms.CharField(widget=forms.HiddenInput)
    email = forms.CharField(label="A törlendő fiók pontos e-mail-címe", max_length=254, strip=False, widget=forms.EmailInput)


XML_TEXT = r"\A[\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]+\Z"
NAV_NONBLANK = r"\A[^\r\n]*[^ \t\r\n][^\r\n]*\Z"
for field_name, (label, length) in OPTIONAL_FIELDS.items():
    base_name = field_name.removeprefix("site_")
    if field_name.startswith("site_"):
        field = deepcopy(ProfileForm.base_fields[base_name])
        field.label = label
        field.required = False
        if base_name in {"city", "address"}:
            field.strip = False
            field.validators.append(RegexValidator(NAV_NONBLANK, "Adjon meg nem üres szöveget."))
        field.validators.append(RegexValidator(XML_TEXT, "Csak érvényes szövegkarakter adható meg."))
    else:
        field = forms.RegexField(
            label=label, max_length=length, required=False, strip=False,
            regex=XML_TEXT if field_name == "address_card_number" else NAV_NONBLANK,
            error_messages={"invalid": "Adjon meg érvényes, nem üres azonosítót."},
            validators=[RegexValidator(XML_TEXT, "Csak érvényes szövegkarakter adható meg.")],
        )
    ProfileForm.base_fields[field_name] = field


class ProfileEditForm(ProfileForm):
    mode = forms.ChoiceField(choices=[("edit", "Szerkesztés")], widget=forms.HiddenInput)
    version = StrictIntegerField(min_value=1, max_value=9223372036854775807, widget=forms.HiddenInput)


class BankRowForm(forms.Form):
    number = forms.RegexField(
        label="Bankszámlaszám", max_length=34, required=False, strip=False,
        regex=r"\A(?:[0-9]{8}-[0-9]{8}(?:-[0-9]{8})?|[A-Z]{2}[0-9]{2}[0-9A-Za-z]{11,30})\Z",
        error_messages={"invalid": "Adjon meg 8-8 vagy 8-8-8 számjegyet kötőjelekkel, vagy nemzetközi számlaszámot."},
    )


BankFormSet = forms.formset_factory(BankRowForm, extra=1, can_delete=True)


class PartnerForm(forms.Form):
    seller_name = text("Név", limit=255)
    seller_taxpayer = text("Adószám (törzsszám)", limit=8, numeric=True, pattern=TAXPAYER_PATTERN, hint="Pontosan 8 számjegy.")
    seller_vat = text("ÁFA-kód", limit=1, numeric=True, pattern=VAT_PATTERN, hint="Egy számjegy 1 és 5 között.")
    seller_county = text("Megyekód", limit=2, numeric=True, pattern=COUNTY_PATTERN, hint="Pontosan 2 számjegy.")
    seller_country = text("Országkód", limit=2, pattern=COUNTRY_PATTERN, hint="Két nagybetű, például HU.")
    seller_postal = text("Irányítószám", limit=10, pattern=POSTAL_PATTERN, hint="3–10 karakter; kezdő és záró nagybetű vagy számjegy.")
    seller_city = text("Település", limit=255)
    seller_address = text("Többi címadat", limit=255)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for key in ("seller_vat", "seller_county", "seller_country", "seller_postal", "seller_city", "seller_address"):
            self.fields[key].required = False
