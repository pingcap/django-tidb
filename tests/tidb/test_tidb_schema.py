from unittest import mock

from django.db import DatabaseError, connection, models
from django.db.backends.mysql.schema import (
    DatabaseSchemaEditor as MysqlDatabaseSchemaEditor,
)
from django.test import TestCase

from .models import Course


class AddFieldTests(TestCase):
    def test_add_unique_field_restores_unique_on_error(self):
        """
        add_field() adds a unique field without UNIQUE and creates the unique
        index separately. If adding the column fails, the field is still
        unique afterwards.
        """
        field = models.IntegerField(unique=True, null=True)
        field.set_attributes_from_name("code")
        with mock.patch.object(
            MysqlDatabaseSchemaEditor,
            "add_field",
            side_effect=DatabaseError("add column failed"),
        ):
            with connection.schema_editor(collect_sql=True) as editor:
                with self.assertRaisesMessage(DatabaseError, "add column failed"):
                    editor.add_field(Course, field)
        self.assertIs(field.unique, True)
