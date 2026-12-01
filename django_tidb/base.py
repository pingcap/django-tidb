# Copyright 2021 PingCAP, Inc.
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

"""
TiDB database backend for Django.
Requires mysqlclient: https://pypi.org/project/mysqlclient/
"""

import warnings
from functools import cached_property

from django.db.backends.mysql.base import (
    DatabaseWrapper as MysqlDatabaseWrapper,
)

# Some of these import MySQLdb, so import them after checking if it's installed.
from .features import DatabaseFeatures
from .operations import DatabaseOperations
from .schema import DatabaseSchemaEditor
from .version import is_tidb_x_version, parse_tidb_version


class DatabaseWrapper(MysqlDatabaseWrapper):
    # Django has some hard code for mysql in `JSONFields` and tests through check vendor name,
    # as TiDB is compatible with MySQL, so setting vendor name to mysql is ok.
    vendor = "mysql"
    display_name = "TiDB"

    SchemaEditorClass = DatabaseSchemaEditor
    # Classes instantiated in __init__().
    features_class = DatabaseFeatures
    ops_class = DatabaseOperations

    def get_database_version(self):
        return self.tidb_version

    def check_database_version_supported(self):
        super().check_database_version_supported()
        minimum = self.features.minimum_tidb_x_version
        if self.is_tidb_x and self.tidb_version < minimum:
            warnings.warn(
                "TiDB X CLOUD.%s is older than CLOUD.%s, the oldest TiDB X "
                "version django-tidb supports. Some features, such as "
                "select_for_update(of=...), may not work."
                % (".".join(map(str, self.tidb_version)), ".".join(map(str, minimum))),
                RuntimeWarning,
            )

    @cached_property
    def data_type_check_constraints(self):
        if self.features.supports_column_check_constraints:
            check_constraints = {
                "PositiveBigIntegerField": "`%(column)s` >= 0",
                "PositiveIntegerField": "`%(column)s` >= 0",
                "PositiveSmallIntegerField": "`%(column)s` >= 0",
                "JSONField": "JSON_VALID(`%(column)s`)",
            }
            # MariaDB < 10.4.3 doesn't automatically use the JSON_VALID as
            # a check constraint.
            return check_constraints
        return {}

    @cached_property
    def tidb_version(self):
        version = parse_tidb_version(self.mysql_server_info)
        if version is None:
            raise Exception(
                "Unable to determine Tidb version from version string %r"
                % self.mysql_server_info
            )
        return version

    @cached_property
    def is_tidb_x(self):
        """
        Whether the server runs the TiDB X kernel (TiDB Cloud Essential and
        Premium). Its tidb_version is calendar-based, e.g. (202603, 22).
        """
        return is_tidb_x_version(self.mysql_server_info)
