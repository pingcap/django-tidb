from django.db import IntegrityError, connection
from django.test import TransactionTestCase


class TiDBCheckConstraintFeatureTests(TransactionTestCase):
    available_apps = []

    def tidb_enforces_check_constraints(self):
        table = connection.ops.quote_name("tidb_check_constraint_probe")
        with connection.cursor() as cursor:
            cursor.execute(
                "CREATE TABLE %s (n integer, CONSTRAINT n_gte_0 CHECK (n >= 0))" % table
            )
            try:
                cursor.execute("INSERT INTO %s (n) VALUES (-1)" % table)
            except IntegrityError:
                return True
            else:
                return False
            finally:
                cursor.execute("DROP TABLE %s" % table)

    def test_supports_table_check_constraints(self):
        # The feature must match whether the server enforces CHECK
        # constraints, which depends on the TiDB version and on
        # tidb_enable_check_constraint.
        self.assertIs(
            connection.features.supports_table_check_constraints,
            self.tidb_enforces_check_constraints(),
        )

    def test_supports_table_check_constraints_without_queries(self):
        # Django reads this feature where queries are forbidden, for example
        # in system checks run by a test for a database it doesn't use.
        connection.features.__dict__.pop("supports_table_check_constraints", None)
        with self.assertNumQueries(0):
            connection.features.supports_table_check_constraints
