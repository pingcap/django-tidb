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

from django.db.backends.mysql import compiler
from django.db.models.functions import Chr


class SQLCompilerMixin:
    def compile(self, node):
        # Chr.as_mysql() uses CHAR(... USING utf16), which TiDB doesn't
        # support.
        if isinstance(node, Chr):
            return node.as_sql(
                self,
                self.connection,
                function="CHAR",
                template="%(function)s(%(expressions)s USING utf8mb4)",
            )
        return super().compile(node)


class SQLCompiler(SQLCompilerMixin, compiler.SQLCompiler):
    pass


class SQLInsertCompiler(SQLCompilerMixin, compiler.SQLInsertCompiler):
    pass


class SQLDeleteCompiler(SQLCompilerMixin, compiler.SQLDeleteCompiler):
    pass


class SQLUpdateCompiler(SQLCompilerMixin, compiler.SQLUpdateCompiler):
    pass


class SQLAggregateCompiler(SQLCompilerMixin, compiler.SQLAggregateCompiler):
    pass
