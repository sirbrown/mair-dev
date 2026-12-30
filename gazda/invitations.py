from datetime import timedelta
from uuid import UUID

from django.core import signing
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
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
    pass


def signer():
    return signing.Signer(salt="mair.first-password.invitation")


def is_live(invitation, now):
    return now - invitation.issued_at < timedelta(hours=invitation.invite_hours)


def issue_invitation(request, *, email, name):
    with transaction.atomic():
        # First statement is a write: acquire SQLite's writer slot before
        # reading configuration, addresses or the preceding issue time.
        Configuration.objects.filter(pk=1).update(invite_hours=F("invite_hours"))
        now = timezone.now()
        if Account.objects.filter(email__iexact=email).exists():
            raise AddressInUse
        previous = Invitation.objects.filter(email=email).first()
        if previous is not None:
            if is_live(previous, now):
                raise LiveInvitationExists
            previous.delete()
        hours = Configuration.objects.get(pk=1).invite_hours
        invitation = Invitation.objects.create(email=email, name=name, issued_at=now, invite_hours=hours)
        path = reverse("redeem_invitation", args=[signer().sign(invitation.pk.hex)])
        _, port = split_domain_port(request.get_host())
        authority = f"127.0.0.1:{port}" if port else "127.0.0.1"
        link = f"{request.scheme}://{authority}{path}"
        # Only the local file backend (locmem in tests) is configured. A
        # failed write/close aborts the transaction and invalidates this UUID.
        try:
            captured = send_mail(
                "MAIR – meghívás",
                f"Az első jelszava beállításához nyissa meg ezt a helyi hivatkozást:\n\n{link}\n",
                None,
                [email],
            )
        except OSError as exc:
            raise CaptureFailed from exc
        if captured != 1:
            raise CaptureFailed


def find_live_invitation(token):
    try:
        value = signer().unsign(token)
        identifier = UUID(hex=value)
        if identifier.hex != value:
            return None
    except (signing.BadSignature, ValueError):
        return None
    invitation = Invitation.objects.filter(pk=identifier).first()
    if invitation is not None and is_live(invitation, timezone.now()):
        return invitation
    return None


def consume_invitation(invitation, password):
    # Hash before the write transaction to minimize the SQLite writer hold.
    account = Account(email=invitation.email, name=invitation.name, role=Account.Role.USER)
    account.set_password(password)
    try:
        with transaction.atomic():
            # Single-table fast DELETE is the first DB statement; an earlier
            # read cannot leave a SQLite snapshot that fails to upgrade.
            count, _ = Invitation.objects.filter(pk=invitation.pk).delete()
            if count != 1 or not is_live(invitation, timezone.now()):
                raise InvalidInvitation
            account.save(force_insert=True)
    except IntegrityError:
        if not Account.objects.filter(email__iexact=invitation.email).exists():
            raise
        raise InvalidInvitation from None
    return account
