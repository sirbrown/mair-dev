from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import SuspiciousOperation
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from .error_tracking import SECURITY_REASONS, mark_error
from .forms import (
    BankFormSet, ConfigurationForm, FirstPasswordForm, InvitationForm, LoginForm,
    ProfileEditForm, ProfileForm, SetupForm,
)
from .invitations import (
    AddressInUse, CaptureFailed, InvalidInvitation, LiveInvitationExists,
    consume_invitation, find_live_invitation, issue_invitation, take_writer_slot,
)
from .models import Account, BankAccount, Configuration, FarmerProfile, Invitation, SetupReservation, setup_finished


def error_page(request, status, title, detail, *, reason=None, back=None):
    if status < 500 or reason is not None:
        if not getattr(request, "error_logged", False):
            mark_error(request, reason, status=status, kind="biztonság" if reason == "csrf" else "alkalmazás")
    return render(request, "gazda/error.html", {
        "title": title, "detail": detail, "back": back, "hide_auth_nav": status >= 500,
    }, status=status)


def form_page(request, template, context, *, reason="űrlaphiba"):
    form = context["form"]
    banks = context.get("banks")
    if (form.is_bound and form.errors) or (banks is not None and banks.is_bound and not banks.is_valid()):
        if not getattr(request, "error_logged", False):
            mark_error(request, reason, status=200)
    return render(request, template, context)


def bad_request(request, exception=None):
    if isinstance(exception, SuspiciousOperation) and not getattr(request, "error_logged", False):
        reason = SECURITY_REASONS.get(type(exception).__name__, "biztonsági_kérés")
        mark_error(request, reason, status=400, kind="biztonság")
    return error_page(request, 400, "Érvénytelen kérés", "A kérés nem várt mezőt tartalmaz vagy nem dolgozható fel.")


def forbidden(request, exception=None):
    return error_page(request, 403, "Nincs hozzáférés", "Ehhez a művelethez nincs jogosultsága.")


def csrf_failure(request, reason=""):
    return error_page(request, 403, "A kérés nem ellenőrizhető", "Nyissa meg újra az űrlapot, majd próbálkozzon újra.", reason="csrf")


def not_found(request, exception=None):
    return error_page(request, 404, "Az oldal nem érhető el", "Ezen a címen nincs elérhető oldal.")


@never_cache
def server_error(request):
    return error_page(request, 500, "Váratlan hiba", "Próbálkozzon újra később.")


def unexpected_fields(request, form_class):
    return set(request.POST).difference(form_class.base_fields, {"csrfmiddlewaretoken"}) | {
        name for name, values in request.POST.lists() if len(values) != 1
    }


def create_account(values, role):
    return Account.objects.create_user(
        email=values["email"], name=values["name"], password=values["password"], role=role
    )


@require_http_methods(["GET"])
def home(request):
    return redirect("profile" if request.user.is_authenticated else "login")


@require_http_methods(["GET", "POST"])
def setup(request):
    form = SetupForm(request.POST if request.method == "POST" else None)
    setup_available = bool(settings.MAIR_SETUP_CODE)
    if request.method == "POST":
        if unexpected_fields(request, SetupForm):
            return bad_request(request)
        valid = form.is_valid()
        if not setup_available:
            form.add_error("setup_code", "A telepítői kód nincs beállítva. Kérje a helyi üzemeltető segítségét.")
        elif "setup_code" in form.cleaned_data and not constant_time_compare(
            settings.MAIR_SETUP_CODE, form.cleaned_data["setup_code"]
        ):
            form.add_error("setup_code", "A telepítői kód hibás.")
        elif valid:
            try:
                with transaction.atomic():
                    # Begin with a write, not a read-to-write SQLite lock upgrade.
                    SetupReservation.objects.create()
                    create_account(form.cleaned_data, Account.Role.ADMIN)
            except IntegrityError:
                if setup_finished():
                    return not_found(request)
                raise
            return redirect("login")
    if not setup_available:
        mark_error(request, "hiányzó_telepítőkód", status=200)
    return form_page(request, "gazda/setup.html", {"form": form, "setup_available": setup_available})


@require_http_methods(["GET", "POST"])
def sign_in(request):
    if request.user.is_authenticated:
        return redirect("profile")
    form = LoginForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and (unexpected_fields(request, LoginForm) or request.FILES):
        return bad_request(request)
    if request.method == "POST" and form.is_valid():
        account = authenticate(request, **form.cleaned_data)
        if account is not None:
            login(request, account)
            return redirect("profile")
        form.add_error(None, "A megadott e-mail-cím vagy jelszó hibás.")
        mark_error(request, "sikertelen_belépés", status=200, kind="biztonság")
    return form_page(request, "gazda/login.html", {
        "form": form, "registration_requested": registration_receipt(request) if request.method == "GET" else False,
    })


def registration_receipt(request):
    identifier = request.session.pop("registration_requested", None)
    if isinstance(identifier, str):
        request.show_error_id = identifier
        return True
    return bool(identifier)


@require_http_methods(["GET", "POST"])
def register_user(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = InvitationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if unexpected_fields(request, InvitationForm) or request.FILES:
            return bad_request(request)
        if form.is_valid():
            reason = "regisztráció_fogadva"
            try:
                issue_invitation(request, **form.cleaned_data, public=True)
            except AddressInUse:
                reason = "foglalt_cím"
            except LiveInvitationExists:
                reason = "függő_link"
            except CaptureFailed:
                reason = "levélírás"
            mark_error(request, reason, status=302, kind="nyilvános_kérés")
            request.session["registration_requested"] = request.error_id
            return redirect("login")
    return form_page(request, "gazda/register_user.html", {"form": form})


@require_POST
def sign_out(request):
    logout(request)
    return redirect("login")


@require_http_methods(["GET", "POST"])
def configuration(request):
    if request.user.role != Account.Role.ADMIN:
        return forbidden(request)
    current = Configuration.objects.get(pk=1)
    form = ConfigurationForm(
        request.POST if request.method == "POST" else None,
        initial={"invite_hours": current.invite_hours},
    )
    if request.method == "POST":
        if unexpected_fields(request, ConfigurationForm):
            return bad_request(request)
        if form.is_valid():
            actor = request.user
            try:
                with transaction.atomic():
                    take_writer_slot()
                    if not Account.objects.filter(
                        pk=actor.pk, version=actor.version, role=Account.Role.ADMIN, is_active=True,
                    ).exists():
                        raise PermissionError
                    Configuration.objects.filter(pk=1).update(invite_hours=form.cleaned_data["invite_hours"])
            except PermissionError:
                return forbidden(request)
            return redirect("configuration")
    return form_page(request, "gazda/configuration.html", {"form": form})


@require_http_methods(["GET", "POST"])
def new_user(request):
    if request.user.role != Account.Role.ADMIN:
        return forbidden(request)
    form = InvitationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if unexpected_fields(request, InvitationForm) or request.FILES:
            return bad_request(request)
        if form.is_valid():
            try:
                issue_invitation(request, **form.cleaned_data, actor=request.user)
            except PermissionError:
                return forbidden(request)
            except AddressInUse:
                form.add_error("email", "Ez az e-mail-cím már használatban van. Használja a fiók sorában elérhető műveleteket.")
            except LiveInvitationExists:
                form.add_error("email", "Erre az e-mail-címre már van érvényes meghívó.")
            except CaptureFailed:
                mark_error(request, "levélírás", status=200)
                form.add_error(None, "A helyi levélbefogás sikertelen. Próbálkozzon újra.")
            else:
                request.session["invitation_captured"] = True
                return redirect("new_user")
    return form_page(request, "gazda/new_user.html", {
        "form": form, "captured": request.session.pop("invitation_captured", False)
    })


def invalid_invitation(request, reason):
    return error_page(
        request, 400, "A meghívó nem érvényes",
        "Ezzel a linkkel nem lehet jelszót beállítani. Indítson új regisztrációt a belépőoldalról, vagy kérjen új meghívót az Admintól.",
        reason=reason, back="register_user",
    )


@require_http_methods(["GET", "POST"])
def redeem_invitation(request, token):
    if request.user.is_authenticated:
        return redirect("home")
    if request.method == "POST" and (unexpected_fields(request, FirstPasswordForm) or request.FILES):
        return bad_request(request)
    try:
        invitation = find_live_invitation(token)
    except InvalidInvitation as exc:
        return invalid_invitation(request, exc.reason)
    form = FirstPasswordForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if form.is_valid():
            try:
                account = consume_invitation(invitation, form.cleaned_data["password"])
            except InvalidInvitation as exc:
                return invalid_invitation(request, exc.reason)
            if invitation.purpose == Invitation.Purpose.RESET:
                return redirect("login")
            login(request, account)
            return redirect("home")
    return form_page(request, "gazda/redeem_invitation.html", {"form": form, "purpose": invitation.purpose})



def require_farmer_profile(view):
    """Profilfüggő nézetek szerveroldali előfeltétele."""
    from functools import wraps

    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        if not FarmerProfile.objects.filter(owner=request.user).exists():
            return error_page(request, 403, "Gazdálkodói profil szükséges",
                              "A folytatáshoz rögzítse a saját gazdálkodói profilját.", back="profile")
        return view(request, *args, **kwargs)

    return wrapped


@require_http_methods(["GET", "POST"])
def profile(request):
    profiles = FarmerProfile.objects.filter(owner=request.user)
    if request.method == "GET":
        if set(request.GET) - {"szerkesztes"} or (
            "szerkesztes" in request.GET and request.GET["szerkesztes"] != "1"
        ):
            return bad_request(request)
        saved = profiles.first()
        if saved is not None:
            initial = {name: getattr(saved, name) for name in ProfileForm.base_fields}
            numbers = list(saved.bank_accounts.values_list("number", flat=True))
            if request.GET.get("szerkesztes") == "1":
                form = ProfileEditForm(initial=initial | {"mode": "edit", "version": saved.version})
                banks = BankFormSet(prefix="bank", initial=[{"number": value} for value in numbers])
                return profile_form(request, form, banks, True)
            return render(request, "gazda/profile.html", {
                "groups": ProfileForm(initial=initial).groups(), "saved": True, "numbers": numbers,
            })
        return profile_form(request, ProfileForm(), BankFormSet(prefix="bank"), False)

    editing = "mode" in request.POST or "version" in request.POST
    form_class = ProfileEditForm if editing else ProfileForm
    banks = BankFormSet(request.POST, prefix="bank")
    # A korábbi egyszerű profil-létrehozó POST továbbra is használható.
    bank_post = any(name.startswith("bank-") for name in request.POST)
    if request.FILES or request.GET or any(len(values) != 1 for _, values in request.POST.lists()):
        return bad_request(request)
    bank_fields = set()
    if bank_post:
        bank_fields.update(banks.management_form.fields)
        bank_fields = {f"bank-{name}" for name in bank_fields}
        bank_fields.update(f"{row.prefix}-{name}" for row in banks.forms for name in row.fields)
    if unexpected_fields(request, form_class) - bank_fields:
        return bad_request(request)
    if not bank_post:
        banks = BankFormSet(prefix="bank")
    form = form_class(request.POST)
    if not editing and profiles.exists():
        return profile_conflict(request)
    valid = form.is_valid()
    banks_valid = not bank_post or banks.is_valid()
    if editing and (not bank_post or form.has_error("version", "required") or form.has_error("mode", "required")):
        return profile_conflict(request)
    if not valid or not banks_valid:
        return profile_form(request, form, banks, editing)
    values = {name: form.cleaned_data[name] for name in ProfileForm.base_fields}
    numbers = [row.cleaned_data["number"] for row in banks.forms
               if bank_post and row.cleaned_data.get("number") and not row.cleaned_data.get("DELETE")]
    with transaction.atomic():
        take_writer_slot()
        if not Account.objects.filter(pk=request.user.pk, is_active=True, version=request.user.version).exists():
            return forbidden(request)
        saved = profiles.first()
        if editing:
            if saved is None or saved.version != form.cleaned_data["version"]:
                return profile_conflict(request)
            for name, value in values.items():
                setattr(saved, name, value)
            saved.version += 1
            saved.save(update_fields=[*values, "version"])
            saved.bank_accounts.all().delete()
        else:
            if saved is not None:
                return profile_conflict(request)
            saved = profiles.create(owner=request.user, **values)
        BankAccount.objects.bulk_create(
            [BankAccount(profile=saved, position=index, number=number) for index, number in enumerate(numbers)]
        )
    return redirect("profile")


def profile_form(request, form, banks, editing):
    return form_page(request, "gazda/profile.html", {
        "form": form, "groups": form.groups(), "banks": banks, "editing": editing,
    })


def profile_conflict(request):
    return error_page(request, 409, "A profil már létezik vagy időközben megváltozott",
                      "A mentett adatok nem változtak. Töltse újra a profilt.", back="profile",
                      reason="profil_ütközés")
