"""A helyi kiszolgáló HTTP-hibákat sem írhat ki nyers kérésadatokkal."""
import sys

from django.conf import settings
from django.contrib.staticfiles.management.commands.runserver import Command as StaticRunserver
from django.core.servers.basehttp import ServerHandler, WSGIRequestHandler, WSGIServer

from gazda.error_tracking import mark_error


def safe_document(title, identifier):
    return (
        f'<!doctype html><html lang="hu"><meta charset="utf-8"><title>{title}</title>'
        f'<h1>{title}</h1><p>Hibaazonosító: <code>{identifier}</code></p>'
        f'<footer>{settings.MAIR_VERSION}</footer></html>'
    ).encode()


class PrivateWSGIHandler(ServerHandler):
    def log_exception(self, exc_info):
        self.error_identifier = mark_error(
            None, "wsgi_hiba", status=500, kind="szerver", exc_info=exc_info,
        )

    def error_output(self, environ, start_response):
        identifier = self.error_identifier
        body = safe_document("Váratlan hiba", identifier)
        start_response("500 Internal Server Error", [
            ("Content-Type", "text/html; charset=utf-8"), ("X-Error-ID", identifier),
            ("Cache-Control", "no-store"), ("Content-Length", str(len(body))),
        ], sys.exc_info())
        return [body]


class PrivateRequestHandler(WSGIRequestHandler):
    def log_request(self, code="-", size="-"):
        # A WSGI-kéréseket az alkalmazás rögzíti, a protokollhibákat a send_error.
        pass

    def send_error(self, code, message=None, explain=None):
        identifier = mark_error(None, "http_protokoll", status=code, kind="szerver")
        body = safe_document("Érvénytelen kérés", identifier)
        self.close_connection = True
        if not self.request_version or self.request_version == "HTTP/0.9":
            self.request_version = "HTTP/1.1"
        self.send_response_only(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Error-ID", identifier)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def handle_one_request(self):
        # A Django 5.2 WSGIRequestHandler rövid adaptere saját WSGI hibakezelővel;
        # a protokollértelmezés marad a szabványos parse_request feladata.
        self.raw_requestline = self.rfile.readline(65537)
        if len(self.raw_requestline) > 65536:
            self.requestline = self.request_version = self.command = ""
            self.send_error(414)
            return
        if not self.parse_request():
            return
        handler = PrivateWSGIHandler(self.rfile, self.wfile, self.get_stderr(), self.get_environ())
        handler.request_handler = self
        handler.run(self.server.get_app())


class PrivateServer(WSGIServer):
    def __init__(self, address, handler, *args, **kwargs):
        super().__init__(address, PrivateRequestHandler, *args, **kwargs)

    def handle_error(self, request, client_address):
        mark_error(None, "válasz_nélküli_hiba", kind="szerver", exc_info=sys.exc_info())


class Command(StaticRunserver):
    server_cls = PrivateServer
