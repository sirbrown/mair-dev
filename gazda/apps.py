from decimal import Decimal

from django.apps import AppConfig
from django.db.backends.signals import connection_created


DECIMAL_COLLATION = "mair_decimal"


def install_decimal_collation(sender, connection, **kwargs):
    if connection.vendor == "sqlite":
        def compare(left, right):
            a, b = Decimal(left), Decimal(right)
            return (a > b) - (a < b)
        connection.connection.create_collation(DECIMAL_COLLATION, compare)


class GazdaConfig(AppConfig):
    name = "gazda"

    def ready(self):
        connection_created.connect(install_decimal_collation, dispatch_uid="gazda.mair_decimal")
