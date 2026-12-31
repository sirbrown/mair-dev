"""Helyi hibanapló: a naplórekordokból csak engedélyezett adat kerül ki."""
import json
import logging
import os
import sqlite3
import sys
import threading
from contextvars import ContextVar
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.utils.cache import add_never_cache_headers

current_request = ContextVar("mair_request", default=None)
OPERATIONS = frozenset({
    "home", "setup", "login", "register_user", "logout", "new_user", "configuration",
    "redeem_invitation", "profile", "accounts", "account_role", "account_password",
    "account_disable", "account_reactivate", "account_delete",
    "invoice_archive", "invoice_upload", "invoice_run", "invoice_download", "archive_delete",
    "invoice_list", "invoice_detail", "invoice_delete", "partner_list", "partner_new",
    "partner_edit", "partner_delete",
})
STATUS_REASONS = {
    400: "érvénytelen_kérés", 403: "tiltott", 404: "nem_található",
    405: "tiltott_metódus", 409: "ütközés", 500: "váratlan_hiba",
}
SECURITY_REASONS = {
    "DisallowedHost": "hibás_host", "csrf": "csrf", "TooManyFieldsSent": "túl_sok_mező",
    "RequestDataTooBig": "túl_nagy_kérés", "TooManyFilesSent": "túl_sok_fájl",
}
lock = threading.RLock()
file_handler = None


class PrivateRotatingFile(RotatingFileHandler):
    def _open(self):
        fd = os.open(self.baseFilename, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        try:
            os.fchmod(fd, 0o600)
            return os.fdopen(fd, "a", encoding="utf-8")
        except BaseException:
            os.close(fd)
            raise

    def shouldRollover(self, record):
        if self.stream is None:
            self.stream = self._open()
        self.stream.seek(0, os.SEEK_END)
        size = self.stream.tell()
        next_size = len((self.format(record) + self.terminator).encode("utf-8"))
        return size > 0 and size + next_size >= self.maxBytes

    def handleError(self, record):
        fallback(record.getMessage())


def fallback(line):
    try:
        sys.stderr.write(line + '\nMAIR: a hibanaplófájl nem írható.\n')
    except (OSError, ValueError):
        pass


def write_event(event):
    global file_handler
    line = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
    with lock:
        try:
            path = Path(settings.MAIR_LOG_PATH).expanduser()
            path = path.parent.resolve() / path.name
            served = [settings.BASE_DIR, settings.STATIC_ROOT, settings.MEDIA_ROOT]
            if path.is_symlink() or any(path.is_relative_to(Path(p).resolve()) for p in served if p):
                raise OSError
            if file_handler is None or file_handler.baseFilename != str(path):
                if file_handler is not None:
                    file_handler.close()
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                file_handler = PrivateRotatingFile(
                    path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8", delay=True,
                )
            file_handler.handle(logging.LogRecord("mair", logging.ERROR, "", 0, line, (), None))
        except (OSError, ValueError, RuntimeError):
            fallback(line)


def mark_error(request, reason=None, *, status=None, kind="alkalmazás", exc_info=None, operation=None):
    if request is not None:
        if not hasattr(request, "error_id"):
            request.error_id = str(uuid4())
        identifier = request.error_id
        request.error_logged = True
        match = getattr(request, "resolver_match", None)
        operation = operation or getattr(match, "url_name", None)
    else:
        identifier = str(uuid4())
    data = {
        "id": identifier, "idő": datetime.now(timezone.utc).isoformat(), "verzió": settings.MAIR_VERSION,
        "szint": "ERROR" if status is None or status >= 500 else "WARNING",
        "művelet": operation if operation in OPERATIONS else "ismeretlen",
        "típus": kind, "ok": reason or STATUS_REASONS.get(status, "http_hiba"),
    }
    if status is not None:
        data["http"] = status
    if exc_info and exc_info[2] and (status is None or status >= 500):
        exc, tb = exc_info[1:]
        if isinstance(getattr(exc, "__cause__", None), sqlite3.OperationalError):
            if getattr(exc.__cause__, "sqlite_errorcode", None) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                data["ok"] = "sqlite_zárolás"
        while tb.tb_next:
            tb = tb.tb_next
        frame = tb.tb_frame
        data.update(modul=frame.f_globals.get("__name__", "ismeretlen"),
                    függvény=frame.f_code.co_name, sor=tb.tb_lineno)
    write_event(data)
    return identifier


class SafeDjangoHandler(logging.Handler):
    def emit(self, record):
        if record.levelno < logging.WARNING:
            return
        family = record.name.split(".")[1]
        request = getattr(record, "request", None)
        if not hasattr(request, "META"):
            request = current_request.get()
        status = getattr(record, "status_code", None)
        if status is not None and not isinstance(status, int):
            status = None
        if family == "security":
            reason = SECURITY_REASONS.get(record.name.rsplit(".", 1)[-1], "biztonsági_kérés")
            if status is None:
                status = 403 if reason == "csrf" else 400
            kind = "biztonság"
        else:
            reason = STATUS_REASONS.get(status, "szerverhiba")
            kind = "szerver" if family == "server" or status is None or status >= 500 else "http"
        if request is not None and getattr(request, "error_logged", False):
            return
        mark_error(request, reason, status=status, kind=kind, exc_info=record.exc_info)


def tracking_middleware(get_response):
    def middleware(request):
        request.error_id = str(uuid4())
        token = current_request.set(request)
        try:
            response = get_response(request)
            status = response.status_code
            if status >= 400 and not getattr(request, "error_logged", False):
                mark_error(request, status=status)
            if status == 405:
                from .views import error_page
                original = response
                response = error_page(request, 405, "Tiltott metódus", "Ez a művelet így nem érhető el.")
                for header, value in original.items():
                    if header != "Content-Type":
                        response[header] = value
            if getattr(request, "error_logged", False) or getattr(request, "show_error_id", None):
                response["X-Error-ID"] = getattr(request, "show_error_id", None) or request.error_id
            if request.path_info.startswith("/meghivas/"):
                response["Referrer-Policy"] = "no-referrer"
                add_never_cache_headers(response)
            return response
        finally:
            current_request.reset(token)
    return middleware
