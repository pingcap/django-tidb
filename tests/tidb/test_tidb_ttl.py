import re
from datetime import timedelta
from unittest import mock

from django.core import checks
from django.db import connection, migrations, models
from django.db.migrations.autodetector import MigrationAutodetector
from django.db.migrations.questioner import MigrationQuestioner
from django.db.migrations.state import ModelState, ProjectState
from django.db.migrations.writer import MigrationWriter
from django.test import SimpleTestCase, TransactionTestCase
from django.test.utils import isolate_apps

from django_tidb.constraints import TTL

# TTL_JOB_INTERVAL follows on TiDB v7.1 and later. Its default depends on the
# version, so it isn't compared.
TTL_PATTERN = re.compile(
    r"TTL=`(\w+)` \+ INTERVAL (\d+ \w+) \*/ /\*T!\[ttl\] TTL_ENABLE='(\w+)'"
)


def ttl(field="created", days=90, **kwargs):
    return TTL(
        field=field, expire_after=timedelta(days=days), name="event_ttl", **kwargs
    )


class TTLTests(SimpleTestCase):
    def test_deconstruct(self):
        path, args, kwargs = ttl().deconstruct()
        self.assertEqual(path, "django_tidb.constraints.TTL")
        self.assertEqual(args, ())
        self.assertEqual(
            kwargs,
            {
                "name": "event_ttl",
                "field": "created",
                "expire_after": timedelta(days=90),
            },
        )
        kwargs = ttl(enabled=False).deconstruct()[2]
        self.assertIs(kwargs["enabled"], False)

    def test_clone(self):
        for constraint in (ttl(), ttl(enabled=False)):
            with self.subTest(constraint=constraint):
                self.assertEqual(constraint.clone(), constraint)

    def test_eq(self):
        self.assertEqual(ttl(), ttl())
        self.assertEqual(ttl(), mock.ANY)
        self.assertNotEqual(ttl(), ttl(field="updated"))
        self.assertNotEqual(ttl(), ttl(days=30))
        self.assertNotEqual(ttl(), ttl(enabled=False))
        self.assertNotEqual(
            ttl(), TTL(field="created", expire_after=timedelta(days=90), name="other")
        )
        self.assertNotEqual(ttl(), "event_ttl")

    def test_repr(self):
        self.assertEqual(
            repr(ttl(enabled=False)),
            "<TTL: field='created' expire_after=datetime.timedelta(days=90) "
            "name='event_ttl' enabled=False>",
        )

    def test_invalid_expire_after(self):
        for value in (90, "90 DAY", timedelta(days=-1), timedelta(milliseconds=1500)):
            with self.subTest(value=value):
                with self.assertRaisesMessage(ValueError, "TTL.expire_after must be"):
                    TTL(field="created", expire_after=value, name="event_ttl")

    def test_invalid_field(self):
        with self.assertRaisesMessage(ValueError, "TTL.field must be"):
            ttl(field=["created", "updated"])

    def test_invalid_enabled(self):
        with self.assertRaisesMessage(ValueError, "TTL.enabled must be"):
            ttl(enabled="OFF")


@isolate_apps("tidb")
class TTLCheckTests(TransactionTestCase):
    available_apps = ["tidb"]

    def check_ids(self, model):
        errors = model.check(databases={"default"})
        self.assertTrue(all(isinstance(e, checks.Error) for e in errors), errors)
        return [e.id for e in errors]

    def test_valid(self):
        class Event(models.Model):
            created = models.DateTimeField()

            class Meta:
                app_label = "tidb"
                constraints = [ttl()]

        class DateEvent(models.Model):
            created = models.DateField()

            class Meta:
                app_label = "tidb"
                constraints = [ttl()]

        self.assertEqual(self.check_ids(Event), [])
        self.assertEqual(self.check_ids(DateEvent), [])

    def test_missing_field(self):
        class Event(models.Model):
            class Meta:
                app_label = "tidb"
                constraints = [ttl()]

        self.assertEqual(self.check_ids(Event), ["models.E012"])

    def test_wrong_field_type(self):
        class Event(models.Model):
            created = models.IntegerField()

            class Meta:
                app_label = "tidb"
                constraints = [ttl()]

        self.assertEqual(self.check_ids(Event), ["django_tidb.E006"])

    def test_two_ttls(self):
        class Event(models.Model):
            created = models.DateTimeField()

            class Meta:
                app_label = "tidb"
                constraints = [
                    ttl(),
                    TTL(field="created", expire_after=timedelta(days=1), name="ttl2"),
                ]

        self.assertEqual(self.check_ids(Event), ["django_tidb.E007"])

    def test_referenced_by_foreign_key(self):
        class Event(models.Model):
            created = models.DateTimeField()
            parent = models.ForeignKey("self", models.CASCADE)
            tags = models.ManyToManyField("Tag")

            class Meta:
                app_label = "tidb"
                constraints = [ttl()]

        class Tag(models.Model):
            class Meta:
                app_label = "tidb"

        class Comment(models.Model):
            event = models.ForeignKey(Event, models.CASCADE, related_name="+")

            class Meta:
                app_label = "tidb"

        class Log(models.Model):
            event = models.ForeignKey(Event, models.CASCADE, db_constraint=False)

            class Meta:
                app_label = "tidb"

        errors = Event.check(databases={"default"})
        if not connection.features.supports_foreign_keys:
            self.assertEqual(errors, [])
            return
        self.assertEqual([e.id for e in errors], ["django_tidb.E008"])
        self.assertIn(
            "tidb.Comment.event, tidb.Event.parent, tidb.Event_tags.event.",
            errors[0].msg,
        )

    def test_referencing_another_table(self):
        class Owner(models.Model):
            class Meta:
                app_label = "tidb"

        class Event(models.Model):
            created = models.DateTimeField()
            owner = models.ForeignKey(Owner, models.CASCADE)

            class Meta:
                app_label = "tidb"
                constraints = [ttl()]

        self.assertEqual(self.check_ids(Event), [])

    def test_parent_referenced_by_foreign_key(self):
        class Base(models.Model):
            class Meta:
                app_label = "tidb"

        class Event(Base):
            created = models.DateTimeField()

            class Meta:
                app_label = "tidb"
                constraints = [ttl()]

        class Comment(models.Model):
            base = models.ForeignKey(Base, models.CASCADE)

            class Meta:
                app_label = "tidb"

        self.assertEqual(self.check_ids(Event), [])


class TTLMigrationTests(TransactionTestCase):
    available_apps = ["tidb"]
    table = "tidb_event"

    def tearDown(self):
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS %s" % self.table)
        super().tearDown()

    def state(self, *constraints, fields=("created", "updated")):
        state = ProjectState()
        state.add_model(
            ModelState(
                "tidb",
                "Event",
                [
                    ("id", models.BigAutoField(primary_key=True)),
                    *((name, models.DateTimeField(null=True)) for name in fields),
                ],
                {"constraints": list(constraints), "indexes": []},
            )
        )
        return state

    def make_operations(self, before, after):
        """Return the operations that makemigrations writes for the change."""
        # The autodetector modifies the states, so pass copies.
        changes = MigrationAutodetector(
            before.clone(), after.clone(), MigrationQuestioner({"ask_rename": True})
        )._detect_changes()
        return [op for m in changes.get("tidb", []) for op in m.operations]

    def migrate(self, before, after):
        """Apply the change and return a function that reverses it."""
        migration = migrations.Migration("ttl", "tidb")
        migration.operations = self.make_operations(before, after)
        with connection.schema_editor() as editor:
            migration.apply(before.clone(), editor)

        def reverse():
            with connection.schema_editor() as editor:
                migration.unapply(before.clone(), editor)

        self.operation_names = [type(op).__name__ for op in migration.operations]
        return reverse

    def get_ttl(self):
        with connection.cursor() as cursor:
            cursor.execute("SHOW CREATE TABLE %s" % self.table)
            match = TTL_PATTERN.search(cursor.fetchone()[1])
        return match and match.groups()

    def test_create_table(self):
        reverse = self.migrate(ProjectState(), self.state(ttl()))
        self.assertEqual(self.operation_names, ["CreateModel"])
        self.assertEqual(self.get_ttl(), ("created", "90 DAY", "ON"))
        reverse()
        self.assertNotIn(self.table, connection.introspection.table_names())

    def test_change(self):
        for before, after, expected_before, expected_after in (
            (
                ttl(),
                ttl(days=30),
                ("created", "90 DAY", "ON"),
                ("created", "30 DAY", "ON"),
            ),
            (
                ttl(),
                ttl("updated"),
                ("created", "90 DAY", "ON"),
                ("updated", "90 DAY", "ON"),
            ),
            (
                ttl(),
                ttl(enabled=False),
                ("created", "90 DAY", "ON"),
                ("created", "90 DAY", "OFF"),
            ),
        ):
            with self.subTest(after=after):
                drop = self.migrate(ProjectState(), self.state(before))
                reverse = self.migrate(self.state(before), self.state(after))
                self.assertEqual(
                    self.operation_names, ["RemoveConstraint", "AddConstraint"]
                )
                self.assertEqual(self.get_ttl(), expected_after)
                reverse()
                self.assertEqual(self.get_ttl(), expected_before)
                drop()

    def test_remove(self):
        self.migrate(ProjectState(), self.state(ttl()))
        reverse = self.migrate(self.state(ttl()), self.state())
        self.assertEqual(self.operation_names, ["RemoveConstraint"])
        self.assertIsNone(self.get_ttl())
        reverse()
        self.assertEqual(self.get_ttl(), ("created", "90 DAY", "ON"))

    def test_add_to_existing_table(self):
        self.migrate(ProjectState(), self.state())
        reverse = self.migrate(self.state(), self.state(ttl(enabled=False)))
        self.assertEqual(self.operation_names, ["AddConstraint"])
        self.assertEqual(self.get_ttl(), ("created", "90 DAY", "OFF"))
        reverse()
        self.assertIsNone(self.get_ttl())

    def test_create_and_change_in_one_migration(self):
        for after, expected in (
            (None, None),
            (ttl(days=30), ("created", "30 DAY", "ON")),
        ):
            with self.subTest(after=after):
                migration = migrations.Migration("ttl", "tidb")
                migration.operations = [
                    *self.make_operations(ProjectState(), self.state(ttl())),
                    migrations.RemoveConstraint("event", "event_ttl"),
                ]
                if after:
                    migration.operations.append(
                        migrations.AddConstraint("event", after)
                    )
                with connection.schema_editor() as editor:
                    migration.apply(ProjectState(), editor)
                self.assertEqual(self.get_ttl(), expected)
                with connection.cursor() as cursor:
                    cursor.execute("DROP TABLE %s" % self.table)

    def test_no_change(self):
        self.assertEqual(self.make_operations(self.state(ttl()), self.state(ttl())), [])

    def test_rename_field(self):
        before = self.state(ttl(), fields=["created"])
        self.migrate(ProjectState(), before)
        self.migrate(before, self.state(ttl("made"), fields=["made"]))
        self.assertEqual(
            self.operation_names, ["RemoveConstraint", "RenameField", "AddConstraint"]
        )
        self.assertEqual(self.get_ttl(), ("made", "90 DAY", "ON"))

    def test_remove_field_and_ttl(self):
        # TiDB doesn't drop a column that the TTL uses, so the TTL has to be
        # removed first.
        self.migrate(ProjectState(), self.state(ttl()))
        self.migrate(self.state(ttl()), self.state(fields=["updated"]))
        self.assertEqual(self.operation_names, ["RemoveConstraint", "RemoveField"])
        self.assertIsNone(self.get_ttl())

    def test_add_field_and_ttl(self):
        self.migrate(ProjectState(), self.state(fields=["updated"]))
        self.migrate(self.state(fields=["updated"]), self.state(ttl()))
        self.assertEqual(self.operation_names, ["AddField", "AddConstraint"])
        self.assertEqual(self.get_ttl(), ("created", "90 DAY", "ON"))

    def test_expire_after_units(self):
        for expire_after, expected in (
            (timedelta(0), "0 DAY"),
            (timedelta(weeks=2), "14 DAY"),
            (timedelta(hours=36), "129600 SECOND"),
        ):
            with self.subTest(expire_after=expire_after):
                constraint = TTL(
                    field="created", expire_after=expire_after, name="event_ttl"
                )
                drop = self.migrate(ProjectState(), self.state(constraint))
                self.assertEqual(self.get_ttl(), ("created", expected, "ON"))
                drop()

    def test_migration_file(self):
        migration = migrations.Migration("0001_initial", "tidb")
        migration.operations = self.make_operations(self.state(), self.state(ttl()))
        content = MigrationWriter(migration).as_string()
        self.assertIn("import django_tidb.constraints", content)
        self.assertIn("django_tidb.constraints.TTL(", content)

    def test_other_databases_ignore_ttl(self):
        model = self.state(ttl()).apps.get_model("tidb", "Event")
        with mock.patch.object(connection, "display_name", "MySQL"):
            with connection.schema_editor(collect_sql=True) as editor:
                editor.create_model(model)
                editor.add_constraint(model, ttl())
                editor.remove_constraint(model, ttl())
        self.assertEqual(len(editor.collected_sql), 1)
        self.assertNotIn("TTL", editor.collected_sql[0])

    def test_validate_constraints(self):
        model = self.state(ttl()).apps.get_model("tidb", "Event")
        model().validate_constraints()
