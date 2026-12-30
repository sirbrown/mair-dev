from datetime import timedelta
from uuid import UUID

from django.core import signing
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.http.request import split_domain_port
from django.urls import reverse
from django.utils import timezone

from .models import Account, Configuration, Invitation


class AddressInUse(Exception):
    pass


class LiveInvitationExists(Exception):
    pass


class CaptureFailed(Exception):
    pass


class InvalidInvitation(Exception):
    def __init__(self, reason="érvénytelen_link"):
        self.reason = reason


def take_writer_slot():
    """Mindig a tranzakció első művelete, az olvasások előtt."""
    Configuration.objects.filter(pk=1).update(invite_hours=F("invite_hours"))


def signer():
    return signing.Signer(salt="mair.first-password.invitation")


def is_live(invitation, now):
    return now - invitation.issued_at < timedelta(hours=invitation.invite_hours)


def issue_invitation(request, *, email, name, public=False, actor=None):
    with transaction.atomic():
        take_writer_slot()
        if actor is not None and not Account.objects.filter(
            pk=actor.pk, version=actor.version, role=Account.Role.ADMIN, is_active=True,
        ).exists():
            raise PermissionError
        account = Account.objects.filter(email__iexact=email).first()
        if account is not None and (not public or account.is_active):
            raise AddressInUse
        purpose = Invitation.Purpose.REACTIVATE if account else Invitation.Purpose.NEW
        capture_link(request, email=email, name=name if account is None else account.name,
                     purpose=purpose, account=account)


def capture_link(request, *, email, name, purpose, account=None):
    """Csak a hívó írási tranzakciójában használható."""
    now = timezone.now()
    previous = Invitation.objects.filter(email__iexact=email).first()
    if previous is not None:
        if is_live(previous, now) and target_matches(previous):
            raise LiveInvitationExists
        previous.delete()
    hours = Configuration.objects.get(pk=1).invite_hours
    invitation = Invitation.objects.create(
        email=email, name=name, issued_at=now, invite_hours=hours, purpose=purpose,
        account=account, account_version=account.version if account else None,
    )
    path = reverse("redeem_invitation", args=[signer().sign(invitation.pk.hex)])
    _, port = split_domain_port(request.get_host())
    authority = f"127.0.0.1:{port}" if port else "127.0.0.1"
    link = f"{request.scheme}://{authority}{path}"
    subjects = {
        Invitation.Purpose.NEW: "meghívás",
        Invitation.Purpose.RESET: "jelszó-visszaállítás",
        Invitation.Purpose.REACTIVATE: "fiókreaktiválás",
    }
    try:
        captured = send_mail(
            f"MAIR – {subjects[purpose]}",
            f"A jelszava beállításához nyissa meg ezt a helyi hivatkozást:\n\n{link}\n",
            None, [email],
        )
    except OSError as exc:
        raise CaptureFailed from exc
    if captured != 1:
        raise CaptureFailed


def target_matches(invitation):
    if invitation.purpose == Invitation.Purpose.NEW:
        return (invitation.account_id is None and invitation.account_version is None
                and not Account.objects.filter(email__iexact=invitation.email).exists())
    if invitation.purpose not in (Invitation.Purpose.RESET, Invitation.Purpose.REACTIVATE):
        return False
    return Account.objects.filter(
        pk=invitation.account_id, email=invitation.email, version=invitation.account_version,
        is_active=invitation.purpose == Invitation.Purpose.RESET,
    ).exists()


def validate_invitation(invitation):
    if invitation is None or not target_matches(invitation):
        raise InvalidInvitation
    if not is_live(invitation, timezone.now()):
        raise InvalidInvitation("lejárt_link")
    return invitation


def find_live_invitation(token):
    try:
        value = signer().unsign(token)
        identifier = UUID(hex=value)
        if identifier.hex != value:
            raise ValueError
    except (signing.BadSignature, ValueError):
        raise InvalidInvitation from None
    return validate_invitation(Invitation.objects.filter(pk=identifier).first())


def consume_invitation(invitation, password):
    candidate = Account()
    candidate.set_password(password)
    with transaction.atomic():
        take_writer_slot()
        current = validate_invitation(Invitation.objects.filter(pk=invitation.pk).first())
        if current.purpose == Invitation.Purpose.NEW:
            candidate.email, candidate.name = current.email, current.name
            candidate.role = Account.Role.USER
            candidate.save(force_insert=True)
            account = candidate
        else:
            account = Account.objects.get(pk=current.account_id)
            account.password = candidate.password
            account.is_active = True
            account.version += 1
            account.session_version += 1
            account.save(update_fields=["password", "is_active", "version", "session_version"])
        current.delete()
    return account
