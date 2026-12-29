from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles.finders import get_finders
from django.core.mail.backends.filebased import EmailBackend


class PrivateFileBackend(EmailBackend):
    def __init__(self, *args, **kwargs):
        # Prep the directory before Django's filebased backend can create it
        # with permissions inherited from the process umask.
        self._file_path = Path(kwargs.get("file_path") or settings.EMAIL_FILE_PATH)
        path = self._file_path.resolve()
        if settings.STATIC_ROOT and path.is_relative_to(Path(settings.STATIC_ROOT).resolve()):
            raise PermissionError("A helyi levélbefogó nem lehet statikus könyvtárban.")
        for finder in get_finders():
            for _, root in getattr(finder, "locations", ()):
                if path.is_relative_to(Path(root).resolve()):
                    raise PermissionError("A helyi levélbefogó nem lehet statikus könyvtárban.")
            for storage in getattr(finder, "storages", {}).values():
                if path.is_relative_to(Path(storage.location).resolve()):
                    raise PermissionError("A helyi levélbefogó nem lehet statikus könyvtárban.")
        self._file_path.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self._file_path.is_symlink() or self._file_path.stat().st_mode & 0o077:
            raise PermissionError("A helyi levélbefogó nem privát könyvtár.")
        super().__init__(*args, **kwargs)
