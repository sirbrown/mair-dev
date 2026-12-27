from pathlib import Path
from tempfile import TemporaryDirectory

from django.db import connections
from django.test.runner import DiscoverRunner


class FileSQLiteRunner(DiscoverRunner):
    """Use a fresh file so concurrency tests exercise ordinary SQLite locking."""

    def setup_databases(self, **kwargs):
        self.test_directory = TemporaryDirectory(prefix="mair-tests-")
        self.test_config = connections["default"].settings_dict["TEST"]
        self.previous_name = self.test_config["NAME"]
        self.test_config["NAME"] = str(Path(self.test_directory.name) / "test.sqlite3")
        try:
            return super().setup_databases(**kwargs)
        except BaseException:
            self.clean_test_directory()
            raise

    def teardown_databases(self, old_config, **kwargs):
        try:
            super().teardown_databases(old_config, **kwargs)
        finally:
            self.clean_test_directory()

    def clean_test_directory(self):
        self.test_config["NAME"] = self.previous_name
        self.test_directory.cleanup()
