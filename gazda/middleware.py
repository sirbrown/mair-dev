from django.shortcuts import redirect
from django.urls import Resolver404, resolve
from django.utils.cache import add_never_cache_headers

from .models import setup_finished
from .views import not_found


def local_account_gate(get_response):
    def middleware(request):
        request.get_host()  # Apply ALLOWED_HOSTS even on plain GET requests.
        try:
            page = resolve(request.path_info).url_name
        except Resolver404:
            page = None
        finished = setup_finished()
        if not finished and page != "setup":
            response = redirect("setup")
        elif page == "setup" and finished:
            response = not_found(request)
        elif page in {"profile", "new_user", "logout"} and not request.user.is_authenticated:
            response = redirect("login")
        else:
            response = get_response(request)
        add_never_cache_headers(response)
        return response

    return middleware
