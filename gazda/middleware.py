from django.http import HttpResponseNotAllowed
from django.middleware.csrf import CsrfViewMiddleware
from django.shortcuts import redirect
from django.urls import Resolver404, resolve
from django.utils.cache import add_never_cache_headers

from .invoice_views import METHODS as TAX_METHODS, tax_gate
from .models import Account, setup_finished
from .views import forbidden, not_found, redeem_invitation, register_user


ACCOUNT_METHODS = {
    "accounts": ("GET",),
    "new_user": ("GET", "POST"),
    "configuration": ("GET", "POST"),
    "account_delete": ("GET", "POST"),
    **{name: ("POST",) for name in ("account_role", "account_password", "account_disable", "account_reactivate")},
}
ADMIN_PAGES = ACCOUNT_METHODS.keys()


def local_account_gate(get_response):
    def middleware(request):
        try:
            match = resolve(request.path_info)
        except Resolver404:
            match = None
        request.resolver_match = match
        request.get_host()  # Apply ALLOWED_HOSTS even on plain GET requests.
        page = match.url_name if match else None
        finished = setup_finished()
        if not finished and page != "setup":
            response = redirect("setup")
        elif page == "setup" and finished:
            response = not_found(request)
        elif page in {"profile", "logout"} | ADMIN_PAGES and not request.user.is_authenticated:
            response = redirect("login")
        elif page in ADMIN_PAGES and request.user.role != Account.Role.ADMIN:
            response = forbidden(request)
        elif page in ACCOUNT_METHODS and request.method not in ACCOUNT_METHODS[page]:
            response = HttpResponseNotAllowed(ACCOUNT_METHODS[page])
        elif match and match.func in (register_user, redeem_invitation) and request.method not in ("GET", "POST"):
            # A nem támogatott metódusokra a CSRF-ellenőrzés előtt adunk 405-öt.
            response = HttpResponseNotAllowed(("GET", "POST"))
        elif page in TAX_METHODS:
            response = tax_gate(request, page) or get_response(request)
        else:
            response = get_response(request)
        add_never_cache_headers(response)
        return response

    return middleware

class LocalCsrfMiddleware(CsrfViewMiddleware):
    def _origin_verified(self, request):
        # A browser's no-referrer form navigation sends an opaque Origin.
        # Only accept that origin for a browser-declared same-origin
        # navigation to this form. Django still requires its CSRF cookie
        # and a matching form token; all other origins use its normal check.
        if (
            request.method == "POST"
            and request.resolver_match.func is redeem_invitation
            and request.META.get("HTTP_ORIGIN") == "null"
            and request.META.get("HTTP_SEC_FETCH_SITE") == "same-origin"
            and request.META.get("HTTP_SEC_FETCH_MODE") == "navigate"
            and request.META.get("HTTP_SEC_FETCH_DEST") == "document"
        ):
            return True
        return super()._origin_verified(request)
