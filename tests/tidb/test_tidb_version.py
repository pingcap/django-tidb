from unittest import TestCase

from django.db import connection

from django_tidb.base import DatabaseWrapper
from django_tidb.version import parse_tidb_version


class ParseTiDBVersionTests(TestCase):
    def test_self_managed_stable_version(self):
        versions = (
            ("5.7.25-TiDB-v5.1.0-64-gfb0eaf7b4", (5, 1, 0)),
            ("8.0.11-TiDB-v8.5.5", (8, 5, 5)),
        )

        for version_string, expected in versions:
            with self.subTest(version_string=version_string):
                self.assertEqual(parse_tidb_version(version_string), expected)

    def test_self_managed_prerelease_version(self):
        self.assertEqual(
            parse_tidb_version("5.7.25-TiDB-v5.2.0-alpha-385-g0f0b06ab5"),
            (5, 2, 0),
        )

    def test_cloud_version(self):
        self.assertEqual(
            parse_tidb_version("8.0.11-TiDB-CLOUD.202603.9"),
            (202603, 9),
        )

    def test_invalid_versions(self):
        invalid_versions = (
            "",
            "8.0.11",
        )

        for version_string in invalid_versions:
            with self.subTest(version_string=version_string):
                self.assertIsNone(parse_tidb_version(version_string))


class DatabaseWrapperVersionTests(TestCase):
    def make_wrapper(self, version_string):
        wrapper = DatabaseWrapper(connection.settings_dict.copy())
        # Skip the query to the server.
        wrapper.__dict__["mysql_server_info"] = version_string
        return wrapper

    def test_version_is_per_connection(self):
        first = self.make_wrapper("8.0.11-TiDB-v8.5.5")
        second = self.make_wrapper("5.7.25-TiDB-v6.5.9")

        self.assertEqual(first.tidb_version, (8, 5, 5))
        self.assertEqual(second.tidb_version, (6, 5, 9))

    def test_invalid_version(self):
        wrapper = self.make_wrapper("8.0.11")

        with self.assertRaisesRegex(Exception, "Unable to determine Tidb version"):
            wrapper.tidb_version
