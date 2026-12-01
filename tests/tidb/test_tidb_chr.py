from django.db import connections
from django.db.backends.mysql.base import DatabaseWrapper as MySQLDatabaseWrapper
from django.db.models import Value
from django.db.models.functions import Chr
from django.db.models.sql import Query
from django.test import SimpleTestCase


def compile_expression(expression, using_connection):
    compiler = Query(None).get_compiler(connection=using_connection)
    return compiler.compile(expression)


class ChrTests(SimpleTestCase):
    """
    django-tidb replaces Chr.as_mysql because TiDB doesn't support utf16.
    The replacement must keep Django's implementation for connections to
    MySQL in the same process. Compiling the SQL doesn't need a server.
    """

    def test_tidb_uses_utf8mb4(self):
        sql, params = compile_expression(Chr(Value(74)), connections["default"])
        self.assertEqual(sql, "CHAR(%s USING utf8mb4)")
        self.assertEqual(params, (74,))

    def test_mysql_uses_utf16(self):
        mysql_connection = MySQLDatabaseWrapper(
            connections["default"].settings_dict.copy(), alias="mysql"
        )
        sql, params = compile_expression(Chr(Value(74)), mysql_connection)
        self.assertEqual(sql, "CHAR(%s USING utf16)")
        self.assertEqual(params, (74,))
