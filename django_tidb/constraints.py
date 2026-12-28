# Copyright 2026 PingCAP, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# See the License for the specific language governing permissions and
# limitations under the License.

from datetime import timedelta

from django.core import checks
from django.db.backends.ddl_references import Columns, Statement, Table
from django.db.models import BaseConstraint

__all__ = ["TTL"]


class TTL(BaseConstraint):
    """
    Let TiDB delete the rows of a table some time after the value of a column.

        class Meta:
            constraints = [
                TTL(
                    field="created_at",
                    expire_after=timedelta(days=90),
                    name="event_ttl",
                ),
            ]

    TTL is a table option of TiDB, not a constraint. It's declared in
    Meta.constraints because makemigrations detects the changes there. TiDB
    doesn't store the name. Other databases ignore the TTL.
    """

    sql_set_ttl = (
        "ALTER TABLE %(table)s TTL = %(column)s + INTERVAL %(interval)s "
        "TTL_ENABLE = '%(enable)s'"
    )

    def __init__(self, *, field, expire_after, name, enabled=True):
        if not isinstance(field, str):
            raise ValueError("TTL.field must be the name of one field.")
        if (
            not isinstance(expire_after, timedelta)
            or expire_after < timedelta(0)
            or expire_after.microseconds
        ):
            raise ValueError(
                "TTL.expire_after must be a timedelta of zero or more whole seconds."
            )
        if not isinstance(enabled, bool):
            raise ValueError("TTL.enabled must be True or False.")
        super().__init__(name=name)
        self.field = field
        self.expire_after = expire_after
        self.enabled = enabled

    def constraint_sql(self, model, schema_editor):
        # A table option can't go into the column list of CREATE TABLE, so set
        # the TTL with ALTER TABLE after the table is created.
        sql = self.create_sql(model, schema_editor)
        if sql is not None:
            schema_editor.deferred_sql.append(sql)
        return None

    def create_sql(self, model, schema_editor):
        if not self._is_tidb(schema_editor.connection):
            return None
        table = model._meta.db_table
        column = model._meta.get_field(self.field).column
        seconds = self.expire_after.days * 86400 + self.expire_after.seconds
        if seconds % 86400 == 0:
            interval = "%d DAY" % (seconds // 86400)
        else:
            interval = "%d SECOND" % seconds
        return Statement(
            self.sql_set_ttl,
            table=Table(table, schema_editor.quote_name),
            column=Columns(table, [column], schema_editor.quote_name),
            interval=interval,
            enable="ON" if self.enabled else "OFF",
        )

    def remove_sql(self, model, schema_editor):
        if not self._is_tidb(schema_editor.connection):
            return None
        # If the table is created in the same migration, the TTL isn't set yet.
        # Drop the deferred statement, or it would set the TTL after all.
        table = model._meta.db_table
        for sql in schema_editor.deferred_sql:
            if self._is_ttl_statement(sql) and sql.references_table(table):
                schema_editor.deferred_sql.remove(sql)
                return None
        return Statement(
            "ALTER TABLE %(table)s REMOVE TTL",
            table=Table(table, schema_editor.quote_name),
        )

    def validate(self, model, instance, exclude=None, using=None):
        # Any value is valid: the TTL only decides when the row is deleted.
        pass

    def check(self, model, connection):
        errors = model._check_local_fields({self.field}, "constraints")
        if not self._is_tidb(connection):
            return errors
        if not errors:
            errors.extend(self._check_field_type(model, connection))
        errors.extend(self._check_single_ttl(model))
        errors.extend(self._check_not_referenced(model, connection))
        return errors

    def _check_field_type(self, model, connection):
        db_type = model._meta.get_field(self.field).db_type(connection) or ""
        if db_type.startswith(("date", "timestamp")):
            return []
        return [
            checks.Error(
                "The TTL '%s' refers to '%s', which isn't a date or datetime column."
                % (self.name, self.field),
                hint="Use a DateTimeField or a DateField.",
                obj=model,
                id="django_tidb.E006",
            )
        ]

    def _check_single_ttl(self, model):
        # TiDB doesn't raise an error for a second TTL. It replaces the first.
        ttls = [c for c in model._meta.constraints if isinstance(c, TTL)]
        if len(ttls) < 2 or ttls[0] is not self:
            return []
        return [
            checks.Error(
                "A table can have only one TTL, but the model has %d: %s."
                % (len(ttls), ", ".join("'%s'" % ttl.name for ttl in ttls)),
                obj=model,
                id="django_tidb.E007",
            )
        ]

    def _check_not_referenced(self, model, connection):
        # TiDB raises error 8152 for a table that a foreign key refers to.
        if not connection.features.supports_foreign_keys:
            return []
        # Hidden relations include the tables of ManyToManyFields. Relations to
        # a parent model refer to the table of the parent, not to this one.
        references = sorted(
            "%s.%s" % (relation.related_model._meta.label, relation.field.name)
            for relation in model._meta.get_fields(
                include_parents=False, include_hidden=True
            )
            if relation.auto_created
            and not relation.concrete
            and getattr(relation.field, "db_constraint", False)
            and relation.related_model._meta.managed
        )
        if not references:
            return []
        return [
            checks.Error(
                "TiDB doesn't support TTL on a table that a foreign key refers "
                "to. These fields refer to the model: %s." % ", ".join(references),
                hint="Remove the TTL, or set db_constraint=False on the fields.",
                obj=model,
                id="django_tidb.E008",
            )
        ]

    def _is_ttl_statement(self, sql):
        return isinstance(sql, Statement) and sql.template == self.sql_set_ttl

    @staticmethod
    def _is_tidb(connection):
        # The vendor is "mysql" for TiDB as well.
        return connection.display_name == "TiDB"

    def deconstruct(self):
        path, args, kwargs = super().deconstruct()
        kwargs["field"] = self.field
        kwargs["expire_after"] = self.expire_after
        if not self.enabled:
            kwargs["enabled"] = False
        return path, args, kwargs

    def __eq__(self, other):
        if isinstance(other, TTL):
            return (
                self.name == other.name
                and self.field == other.field
                and self.expire_after == other.expire_after
                and self.enabled == other.enabled
            )
        return super().__eq__(other)

    def __repr__(self):
        return "<%s: field=%r expire_after=%r name=%r%s>" % (
            self.__class__.__qualname__,
            self.field,
            self.expire_after,
            self.name,
            "" if self.enabled else " enabled=False",
        )
