from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils.crypto import constant_time_compare
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from .forms import ConfigurationForm, FirstPasswordForm, InvitationForm, LoginForm, ProfileForm, SetupForm
from .invitations import (
    AddressInUse, CaptureFailed, InvalidInvitation, LiveInvitationExists,
    consume_invitation, find_live_invitation, issue_invitation,
)
from .models import Account, Configuration, FarmerProfile, SetupReservation, setup_finished


def error_page(request, status, title, detail):
    return render(request, "gazda/error.html", {"title": title, "detail": detail}, status=status)


def bad_request(request, exception=None):
    return error_page(request, 400, "Érvénytelen kérés", "A kérés nem várt mezőt tartalmaz vagy nem dolgozható fel.")


def forbidden(request, exception=None):
    return error_page(request, 403, "Nincs hozzáférés", "Ehhez a művelethez nincs jogosultsága.")


def csrf_failure(request, reason=""):
    return error_page(request, 403, "A kérés nem ellenőrizhető", "Nyissa meg újra az űrlapot, majd próbálkozzon újra.")


def not_found(request, exception=None):
    return error_page(request, 404, "Az oldal nem érhető el", "Ezen a címen nincs elérhető oldal.")


@never_cache
def server_error(request):
    return error_page(request, 500, "Váratlan hiba", "Próbálkozzon újra később.")


def unexpected_fields(request, form_class):
    return set(request.POST).difference(form_class.base_fields, {"csrfmiddlewaretoken"})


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
    if request.method == "POST":
        if unexpected_fields(request, SetupForm):
            return bad_request(request)
        valid = form.is_valid()
        if not settings.MAIR_SETUP_CODE:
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
    return render(request, "gazda/setup.html", {
        "form": form, "setup_available": bool(settings.MAIR_SETUP_CODE)
    })


@require_http_methods(["GET", "POST"])
def sign_in(request):
    if request.user.is_authenticated:
        return redirect("profile")
    form = LoginForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        account = authenticate(request, **form.cleaned_data)
        if account is not None:
            login(request, account)
            return redirect("profile")
        form.add_error(None, "A megadott e-mail-cím vagy jelszó hibás.")
    return render(request, "gazda/login.html", {
        "form": form, "registration_requested": request.session.pop("registration_requested", False),
    })


@require_http_methods(["GET", "POST"])
def register_user(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = InvitationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if unexpected_fields(request, InvitationForm) or request.FILES:
            return bad_request(request)
        if form.is_valid():
            try:
                issue_invitation(request, **form.cleaned_data)
            except (AddressInUse, LiveInvitationExists):
                # Kívülről a foglalt és az új cím válasza azonos.
                pass
            except CaptureFailed:
                form.add_error(None, "A helyi levélbefogás sikertelen. Próbálkozzon újra.")
                return render(request, "gazda/register_user.html", {"form": form})
            request.session["registration_requested"] = True
            return redirect("login")
    return render(request, "gazda/register_user.html", {"form": form})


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
            Configuration.objects.filter(pk=1).update(invite_hours=form.cleaned_data["invite_hours"])
            return redirect("configuration")
    return render(request, "gazda/configuration.html", {"form": form})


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
                issue_invitation(request, **form.cleaned_data)
            except AddressInUse:
                form.add_error("email", "Ez az e-mail-cím már használatban van.")
            except LiveInvitationExists:
                form.add_error("email", "Erre az e-mail-címre már van érvényes meghívó.")
            except CaptureFailed:
                form.add_error(None, "A helyi levélbefogás sikertelen. Próbálkozzon újra.")
            else:
                request.session["invitation_captured"] = True
                return redirect("new_user")
    return render(request, "gazda/new_user.html", {
        "form": form, "captured": request.session.pop("invitation_captured", False)
    })


def invalid_invitation(request):
    return error_page(
        request, 400, "A meghívó nem érvényes",
        "Ezzel a linkkel nem lehet jelszót beállítani. Indítson új regisztrációt a belépőoldalról, vagy kérjen új meghívót az Admintól.",
    )


@require_http_methods(["GET", "POST"])
def redeem_invitation(request, token):
    if request.user.is_authenticated:
        return redirect("home")
    if request.method == "POST" and (unexpected_fields(request, FirstPasswordForm) or request.FILES):
        return bad_request(request)
    invitation = find_live_invitation(token)
    if invitation is None:
        return invalid_invitation(request)
    form = FirstPasswordForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if form.is_valid():
            try:
                account = consume_invitation(invitation, form.cleaned_data["password"])
            except InvalidInvitation:
                return invalid_invitation(request)
            login(request, account)
            return redirect("home")
    return render(request, "gazda/redeem_invitation.html", {"form": form})


@require_http_methods(["GET", "POST"])
def profile(request):
    profiles = FarmerProfile.objects.filter(owner=request.user)
    if request.method == "POST":
        if unexpected_fields(request, ProfileForm):
            return bad_request(request)
        if profiles.exists():
            return profile_conflict(request)
        form = ProfileForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    profiles.create(owner=request.user, **form.cleaned_data)
            except IntegrityError:
                if profiles.exists():
                    return profile_conflict(request)
                raise
            return redirect("profile")
    else:
        saved = profiles.first()
        if saved is not None:
            form = ProfileForm(initial={
                name: getattr(saved, name) for name in ProfileForm.base_fields
            })
            return render(request, "gazda/profile.html", {"groups": form.groups(), "saved": True})
        form = ProfileForm()
    return render(request, "gazda/profile.html", {"form": form, "groups": form.groups()})


def profile_conflict(request):
    return error_page(request, 409, "A profil már létezik", "A mentett adatok nem változtak.")
