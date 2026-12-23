from datetime import datetime
from decimal import Decimal

from django.db import connection
from django.test import TestCase

from .models import DBDefaultsFunction


class DBDefaultFunctionTests(TestCase):
    """
    field_defaults.DBDefaultsFunction uses expressions that TiDB doesn't
    allow in defaults, so django-tidb doesn't create it. Check the
    expressions that TiDB allows instead.
    """

    def test_db_default_function(self):
        m = DBDefaultsFunction.objects.create()
        if not connection.features.can_return_columns_from_insert:
            m.refresh_from_db()
        self.assertIsInstance(m.number, Decimal)
        self.assertTrue(0 <= m.number <= 1)
        self.assertIsInstance(m.created_at, datetime)
        self.assertEqual(m.created_at.year, datetime.now().year)
