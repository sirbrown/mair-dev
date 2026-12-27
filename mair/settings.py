import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.environ.get("MAIR_SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("A MAIR_SECRET_KEY környezeti változó megadása kötelező.")
MAIR_SETUP_CODE = os.environ.get("MAIR_SETUP_CODE", "")
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1"]
ROOT_URLCONF = "mair.urls"
WSGI_APPLICATION = "mair.wsgi.application"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "gazda",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "gazda.middleware.local_account_gate",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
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
# Django's development access/exception logs can contain raw request URLs.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"discard": {"class": "logging.NullHandler"}},
    "loggers": {
        name: {"handlers": ["discard"], "propagate": False}
        for name in ("django.server", "django.request", "django.security")
    },
}
TEST_RUNNER = "gazda.tests.runner.FileSQLiteRunner"
