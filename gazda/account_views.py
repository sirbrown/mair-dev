from django.core import signing
from django.db import transaction
from django.contrib.auth import logout
from django.shortcuts import redirect, render
from django.utils import timezone

from .forms import AccountActionForm, DeleteAccountForm, RoleForm
from .invitations import CaptureFailed, LiveInvitationExists, capture_link, is_live, take_writer_slot
from .models import Account, Invitation
from .views import bad_request, error_page, form_page, forbidden, not_found, unexpected_fields

ROLE = "account_role"
PASSWORD = "account_password"
DISABLE = "account_disable"
REACTIVATE = "account_reactivate"
DELETE = "account_delete"


class StateConflict(Exception):
    pass


def accounts(request):
    state = request.GET.get("allapot", "mind")
    if state not in {"mind", "aktiv", "inaktiv"} or set(request.GET) - {"allapot"}:
        return bad_request(request)
    rows = Account.objects.order_by("email")
    active_admins = rows.filter(role=Account.Role.ADMIN, is_active=True).count()
    if state != "mind":
        rows = rows.filter(is_active=state == "aktiv")
    rows = list(rows)
    pending = {link.account_id: link for link in Invitation.objects.filter(account_id__in=[row.pk for row in rows])}
    now = timezone.now()
    for row in rows:
        link = pending.get(row.pk)
        row.pending = (link is not None and link.email == row.email and link.account_version == row.version
                       and link.purpose == (Invitation.Purpose.RESET if row.is_active else Invitation.Purpose.REACTIVATE)
                       and is_live(link, now))
        row.is_self = row.pk == request.user.pk
        row.is_last_admin = row.is_active and row.role == Account.Role.ADMIN and active_admins == 1
        row.role_form = RoleForm(initial={"role": row.role, "version": row.version}, auto_id=f"account_{row.pk}_%s")
    return render(request, "gazda/accounts.html", {
        "rows": rows, "state": state, "notice": request.session.pop("account_action_done", False),
    })


def confirmation(account, actor):
    return signing.dumps([account.pk, account.version, actor.pk, actor.version],
                         salt="mair.confirm-account-deletion")


def delete_page(request, target, form=None):
    if form is None:
        form = DeleteAccountForm(initial={"confirmation": confirmation(target, request.user)})
    return form_page(request, "gazda/account_delete.html", {
        "form": form, "target": target,
        "profile": getattr(target, "farmer_profile", None),
    })


def change_account(request, pk):
    action = request.resolver_match.url_name
    if request.method == "GET":
        target = Account.objects.filter(pk=pk).first()
        if target is None:
            return not_found(request)
        if target.is_active and target.role == Account.Role.ADMIN and (
            Account.objects.filter(role=Account.Role.ADMIN, is_active=True).count() == 1
        ):
            return conflict(request, "utolsó_admin", "Az utolsó aktív Admin fiókja nem törölhető.")
        return delete_page(request, target)

    form_class = {ROLE: RoleForm, DELETE: DeleteAccountForm}.get(action, AccountActionForm)
    if unexpected_fields(request, form_class) or request.FILES:
        return bad_request(request)
    form = form_class(request.POST)
    purpose = {PASSWORD: Invitation.Purpose.RESET, REACTIVATE: Invitation.Purpose.REACTIVATE}.get(action)
    try:
        with transaction.atomic():
            take_writer_slot()
            actor = Account.objects.filter(pk=request.user.pk, role=Account.Role.ADMIN, is_active=True).first()
            if actor is None or actor.version != request.user.version:
                return forbidden(request)
            target = Account.objects.filter(pk=pk).first()
            if target is None:
                return not_found(request)
            if not form.is_valid():
                return delete_page(request, target, form) if action == DELETE else action_form(request, form, pk, action)
            values = form.cleaned_data
            if action == DELETE:
                try:
                    attached = signing.loads(values["confirmation"], salt="mair.confirm-account-deletion")
                except signing.BadSignature:
                    attached = None
                if attached != [target.pk, target.version, actor.pk, actor.version]:
                    raise StateConflict("elavult_megerősítés")
                if values["email"] != target.email:
                    form.add_error("email", "A címnek pontosan egyeznie kell a törlendő fiók címével.")
                    return delete_page(request, target, form)
            elif values["version"] != target.version:
                raise StateConflict("elavult_fiók")
            if action == ROLE and actor.pk == target.pk:
                raise StateConflict("saját_szerep")
            if (action in (PASSWORD, DISABLE) and not target.is_active) or (
                action == REACTIVATE and target.is_active
            ):
                raise StateConflict("elavult_állapot")
            reduces_admin = action in (DELETE, DISABLE) or (
                action == ROLE and values["role"] == Account.Role.USER
            )
            if reduces_admin and target.is_active and target.role == Account.Role.ADMIN and not (
                Account.objects.filter(role=Account.Role.ADMIN, is_active=True).exclude(pk=target.pk).exists()
            ):
                raise StateConflict("utolsó_admin")
            if purpose:
                capture_link(request, email=target.email, name=target.name, purpose=purpose, account=target)
            elif action == DELETE:
                Invitation.objects.filter(email__iexact=target.email).delete()
                target.delete()
            elif action == DISABLE or target.role != values.get("role"):
                changes = ["version"]
                target.version += 1
                if action == DISABLE:
                    target.is_active = False
                    target.session_version += 1
                    changes += ["is_active", "session_version"]
                else:
                    target.role = values["role"]
                    changes += ["role"]
                Invitation.objects.filter(email__iexact=target.email).delete()
                target.save(update_fields=changes)
    except StateConflict as exc:
        reason = exc.args[0]
        explanation = {
            "utolsó_admin": "Az utolsó aktív Admin művelete nem engedélyezett.",
            "saját_szerep": "Saját szerepét nem módosíthatja.",
        }.get(reason, "Az adatok megváltoztak, vagy a megerősítés nem ehhez a fiókhoz tartozik.")
        return conflict(request, reason, explanation)
    except LiveInvitationExists:
        return conflict(request, "függő_link", "A fiókhoz már tartozik érvényes beállítólink.")
    except CaptureFailed:
        return error_page(request, 503, "Sikertelen levélbefogás", "A műveletet újra megpróbálhatja.",
                          reason="levélírás")
    if action in (DISABLE, DELETE) and pk == actor.pk:
        logout(request)
        return redirect("login")
    request.session["account_action_done"] = True
    return redirect("accounts")


def conflict(request, reason, detail):
    return error_page(request, 409, "A fiókművelet nem hajtható végre", detail,
                      reason=reason, back="accounts")


def action_form(request, form, pk, action):
    return form_page(request, "gazda/account_action.html", {"form": form, "target_pk": pk, "action": action})
