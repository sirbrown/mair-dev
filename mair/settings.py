import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get("MAIR_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("A MAIR_SECRET_KEY környezeti változó megadása kötelező.")
MAIR_SETUP_CODE = os.environ.get("MAIR_SETUP_CODE", "")
MAIR_VERSION = "0.2.0-dev"
os.environ["OPENPYXL_LXML"] = "False"
os.environ["OPENPYXL_DEFUSEDXML"] = "True"
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1"]
ROOT_URLCONF = "mair.urls"
WSGI_APPLICATION = "mair.wsgi.application"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "gazda",
    "django.contrib.staticfiles",
]
MIDDLEWARE = [
    "gazda.error_tracking.tracking_middleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "gazda.middleware.local_account_gate",
    "gazda.middleware.LocalCsrfMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "gazda.context_processors.application_version",
    ]},
}]
DATABASES = {"default": {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": os.environ.get("MAIR_DB_PATH") or BASE_DIR / "mair.sqlite3",
    "OPTIONS": {"timeout": 20},
}}
AUTH_USER_MODEL = "gazda.Account"
LANGUAGE_CODE = "hu"
TIME_ZONE = "Europe/Budapest"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
CSRF_COOKIE_HTTPONLY = True
CSRF_FAILURE_VIEW = "gazda.views.csrf_failure"
SECURE_REFERRER_POLICY = "same-origin"
EMAIL_BACKEND = "gazda.mail.PrivateFileBackend"
EMAIL_FILE_PATH = os.environ.get("MAIR_MAIL_PATH") or BASE_DIR / ".mair-mail"
DEFAULT_FROM_EMAIL = "mair@localhost"
MAIR_LOG_PATH = os.environ.get("MAIR_LOG_PATH") or (
    Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "mair" / "errors.jsonl"
)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"safe_mair": {"class": "gazda.error_tracking.SafeDjangoHandler"}},
    "loggers": {
        name: {"handlers": ["safe_mair"], "propagate": False, "level": "WARNING"}
        for name in ("django.server", "django.request", "django.security")
    },
}
TEST_RUNNER = "gazda.tests.runner.FileSQLiteRunner"
