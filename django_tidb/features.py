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

from functools import cached_property

import django
from django.db.backends.mysql.features import (
    DatabaseFeatures as MysqlDatabaseFeatures,
)


class DatabaseFeatures(MysqlDatabaseFeatures):
    supports_atomic_references_rename = False
    can_clone_databases = False
    # Unsupported add column and foreign key in single statement
    # https://github.com/pingcap/tidb/issues/45474
    can_create_inline_fk = False
    create_test_procedure_without_params_sql = None
    create_test_procedure_with_int_param_sql = None
    test_collations = {
        "ci": "utf8mb4_general_ci",
        "non_default": "utf8mb4_bin",
        "virtual": "utf8mb4_general_ci",
    }

    minimum_database_version = (5,)
    # The oldest TiDB X kernel (TiDB Cloud Essential, Premium) whose features
    # match the self-managed version checks in this class, e.g. table aliases
    # in FOR UPDATE OF (https://github.com/pingcap/tidb/issues/63035).
    # TiDB X versions are calendar-based: CLOUD.202603.1 -> (202603, 1).
    minimum_tidb_x_version = (202603, 1)

    # TiDB can't use the JSON null literal as a column default: it rejects
    # JSON_EXTRACT() in default expressions (error 3770), which the MySQL
    # backend uses for db_default=JSONNull().
    # https://github.com/pingcap/tidb/issues/73714
    supports_json_null_default = False

    # TiDB can't reset AUTO_INCREMENT between tests. Django resets it with
    # ALTER TABLE ... AUTO_INCREMENT = 1, which TiDB ignores with a warning
    # (1105, "Can't reset AUTO_INCREMENT to 1 without FORCE option"): it needs
    # the FORCE option to set a smaller value. FORCE isn't safe here, because
    # TiDB doesn't skip existing values: if the table still has rows, the next
    # INSERT gets a duplicate key, while MySQL moves to MAX(id) + 1.
    # https://docs.pingcap.com/tidb/stable/auto-increment#restrictions
    supports_sequence_reset = False

    @cached_property
    def supports_foreign_keys(self):
        return self.connection.tidb_version >= (6, 6)

    # on_delete=DB_CASCADE and DB_SET_NULL (Django >= 6.1) rely on the ON
    # DELETE action of a foreign key constraint.
    @cached_property
    def supports_on_delete_db_cascade(self):
        return self.supports_foreign_keys

    @cached_property
    def supports_on_delete_db_null(self):
        return self.supports_foreign_keys

    @cached_property
    def indexes_foreign_keys(self):
        return self.connection.tidb_version >= (6, 6)

    @cached_property
    def supports_transactions(self):
        # https://code.djangoproject.com/ticket/28263
        return self.connection.tidb_version >= (6, 2)

    @cached_property
    def uses_savepoints(self):
        return self.connection.tidb_version >= (6, 2)

    @cached_property
    def can_release_savepoints(self):
        return self.connection.tidb_version >= (6, 2)

    @cached_property
    def django_test_skips(self):
        skips = {
            "This doesn't work on MySQL": {
                "db_functions.comparison.test_greatest.GreatestTests.test_coalesce_workaround",
                "db_functions.comparison.test_least.LeastTests.test_coalesce_workaround",
                # UPDATE ... ORDER BY syntax on MySQL/MariaDB does not support ordering by related fields
                "update.tests.AdvancedTests.test_update_ordered_by_m2m_annotation_desc",
            },
            "MySQL doesn't support functional indexes on a function that "
            "returns JSON": {
                "schema.tests.SchemaTests.test_func_index_json_key_transform",
            },
            "MySQL supports multiplying and dividing DurationFields by a "
            "scalar value but it's not implemented (#25287).": {
                "expressions.tests.FTimeDeltaTests.test_durationfield_multiply_divide",
            },
            "tidb": {
                # Unknown column 'annotations_publisher.id' in 'where clause'
                # https://github.com/pingcap/tidb/issues/45181
                "annotations.tests.NonAggregateAnnotationTestCase.test_annotation_filter_with_subquery",
                # Designed for MySQL only
                "backends.mysql.test_features.TestFeatures.test_supports_transactions",
                "backends.mysql.tests.Tests.test_check_database_version_supported",
                "backends.mysql.test_introspection.StorageEngineTests.test_get_storage_engine",
                "check_framework.test_database.DatabaseCheckTests.test_mysql_strict_mode",
                # Unsupported add column and foreign key in single statement
                "indexes.tests.SchemaIndexesMySQLTests.test_no_index_for_foreignkey",
                # TiDB does not support `JSON` format for `EXPLAIN ANALYZE`
                "queries.test_explain.ExplainTests.test_mysql_analyze",
                "queries.test_explain.ExplainTests.test_mysql_text_to_traditional",
                # TiDB cannot guarantee to always rollback the main thread txn when deadlock occurs
                "transactions.tests.AtomicMySQLTests.test_implicit_savepoint_rollback",
                "filtered_relation.tests.FilteredRelationTests.test_union",
                # [planner:3065]Expression #1 of ORDER BY clause is not in SELECT list, references column '' which is
                # not in SELECT list; this is incompatible with
                "ordering.tests.OrderingTests.test_orders_nulls_first_on_filtered_subquery",
                # Unsupported modify column: this column has primary key flag
                "schema.tests.SchemaTests.test_alter_auto_field_to_char_field",
                "schema.tests.SchemaTests.test_alter_implicit_id_to_explicit",
                # Unsupported modify column: can't remove auto_increment without @@tidb_allow_remove_auto_inc enabled
                "schema.tests.SchemaTests.test_alter_auto_field_to_integer_field",
                # Found wrong number (0) of check constraints for schema_author.height
                "schema.tests.SchemaTests.test_alter_field_default_dropped",
                # Unsupported modify column: can't set auto_increment
                "schema.tests.SchemaTests.test_alter_int_pk_to_autofield_pk",
                "schema.tests.SchemaTests.test_alter_int_pk_to_bigautofield_pk",
                # Unsupported drop primary key when the table's pkIsHandle is true
                "schema.tests.SchemaTests.test_alter_int_pk_to_int_unique",
                # Unsupported drop integer primary key
                "schema.tests.SchemaTests.test_alter_not_unique_field_to_primary_key",
                # Unsupported modify column: can't set auto_increment
                "schema.tests.SchemaTests.test_alter_smallint_pk_to_smallautofield_pk",
                # Unsupported modify column: this column has primary key flag
                "schema.tests.SchemaTests.test_char_field_pk_to_auto_field",
                # Unsupported modify charset from utf8mb4 to utf8
                "schema.tests.SchemaTests.test_ci_cs_db_collation",
                # Unsupported drop integer primary key
                "schema.tests.SchemaTests.test_primary_key",
                "schema.tests.SchemaTests.test_add_auto_field",
                "schema.tests.SchemaTests.test_alter_autofield_pk_to_smallautofield_pk",
                "schema.tests.SchemaTests.test_alter_primary_key_db_collation",
                "schema.tests.SchemaTests.test_alter_primary_key_the_same_name",
                "schema.tests.SchemaTests.test_autofield_to_o2o",
                "update.tests.AdvancedTests.test_update_ordered_by_inline_m2m_annotation",
                "update.tests.AdvancedTests.test_update_ordered_by_m2m_annotation",
                # Result of function ROUND(x, d) is different from MySQL
                # https://github.com/pingcap/tidb/issues/26993
                "db_functions.math.test_round.RoundTests.test_integer_with_negative_precision",
                "db_functions.text.test_chr.ChrTests.test_non_ascii",
                "db_functions.comparison.test_collate.CollateTests.test_collate_filter_ci",
                # Unsupported modifying collation of column from 'utf8mb4_general_ci' to 'utf8mb4_bin'
                # when index is defined on it.
                "migrations.test_operations.OperationTests.test_alter_field_pk_fk_db_collation",
                "migrations.test_executor.ExecutorTests.test_alter_id_type_with_fk",
                "migrations.test_operations.OperationTests.test_alter_field_pk",
                "migrations.test_operations.OperationTests.test_alter_field_reloads_state_on_fk_target_changes",
                "migrations.test_operations.OperationTests.test_rename_field_reloads_state_on_fk_target_changes",
                # Unsupported drop primary key when the table is using clustered index
                "migrations.test_operations.OperationTests.test_composite_pk_operations",
                # 'Adding generated stored column through ALTER TABLE' is not supported for generated columns
                "migrations.test_operations.OperationTests.test_generated_field_changes_output_field",
                # Unsupported modifying the Reorg-Data types on the primary key
                "migrations.test_operations.OperationTests.test_alter_field_pk_fk",
                "migrations.test_operations.OperationTests.test_alter_field_pk_fk_char_to_int",
                "migrations.test_operations.OperationTests.test_add_constraint",
                "migrations.test_operations.OperationTests.test_add_constraint_combinable",
                "migrations.test_operations.OperationTests.test_add_constraint_percent_escaping",
                "migrations.test_operations.OperationTests.test_add_or_constraint",
                "migrations.test_operations.OperationTests.test_create_model_with_constraint",
                "migrations.test_operations.OperationTests.test_remove_constraint",
                "migrations.test_operations.OperationTests.test_alter_field_pk_mti_and_fk_to_base",
                "migrations.test_operations.OperationTests.test_alter_field_pk_mti_fk",
                "migrations.test_operations.OperationTests.test_create_model_with_boolean_expression_in_check_constraint",
                # TiDB doesn't support drop integer primary key
                "migrations.test_operations.OperationTests.test_alter_id_pk_to_uuid_pk",
                # TiDB doesn't allow renaming columns referenced by generated columns (same as MySQL)
                "migrations.test_operations.OperationTests.test_invalid_generated_field_changes_on_rename_virtual",
                # Unsupported adding a stored generated column through ALTER TABLE
                "migrations.test_operations.OperationTests.test_invalid_generated_field_changes_on_rename_stored",
                "migrations.test_operations.OperationTests.test_add_field_after_generated_field",
                "migrations.test_operations.OperationTests.test_add_generated_field_stored",
                "migrations.test_operations.OperationTests.test_invalid_generated_field_changes_stored",
                "migrations.test_operations.OperationTests.test_invalid_generated_field_persistency_change",
                "migrations.test_operations.OperationTests.test_remove_generated_field_stored",
                "schema.tests.SchemaTests.test_add_generated_field_contains",
                "schema.tests.SchemaTests.test_add_db_comment_generated_field",
                # Failed to modify column's default value when has expression index
                # https://github.com/pingcap/tidb/issues/52355
                "migrations.test_operations.OperationTests.test_alter_field_with_func_index",
                # TiDB has limited support for default value expressions
                # https://docs.pingcap.com/tidb/dev/data-type-default-values#specify-expressions-as-default-values
                "migrations.test_operations.OperationTests.test_add_field_database_default_function",
                "migrations.test_operations.OperationTests.test_alter_field_add_database_default_func",
                "schema.tests.SchemaTests.test_add_text_field_with_db_default",
                "schema.tests.SchemaTests.test_db_default_equivalent_sql_noop",
                "schema.tests.SchemaTests.test_db_default_output_field_resolving",
                # about Pessimistic/Optimistic Transaction Model
                "select_for_update.tests.SelectForUpdateTests.test_raw_lock_not_available",
                # https://github.com/pingcap/tidb/issues/61091
                "model_fields.test_jsonfield.TestQuerying.test_lookups_special_chars",
                "model_fields.test_jsonfield.TestQuerying.test_lookups_special_chars_double_quotes",
                # ONLY_FULL_GROUP_BY rejects ANY_VALUE() inside an expression.
                # https://github.com/pingcap/tidb/issues/73986
                "aggregation.tests.AggregateTestCase.test_any_value_aggregate_clause",
                "defer.tests.DeferTests.test_only_with_select_related",
                # This test relies on MySQL's implicit physical scan order,
                # which is an implementation detail rather than a guaranteed feature
                # https://gist.github.com/wd0517/17b30fed4cdffd08a23d18038cee6bc3
                "aggregation.tests.AggregateTestCase.test_string_agg_filter_outerref",
            },
        }
        if self.connection.tidb_version < (5,):
            skips.update(
                {
                    "tidb_before_5": {
                        # Unsupported modify column
                        "schema.tests.SchemaTests.test_rename",
                        "schema.tests.SchemaTests.test_m2m_rename_field_in_target_model",
                        "schema.tests.SchemaTests.test_alter_textual_field_keep_null_status",
                        "schema.tests.SchemaTests.test_alter_text_field_to_time_field",
                        "schema.tests.SchemaTests.test_alter_text_field_to_datetime_field",
                        "schema.tests.SchemaTests.test_alter_text_field_to_date_field",
                        "schema.tests.SchemaTests.test_alter_field_type_and_db_collation",
                        # wrong result
                        "expressions_window.tests.WindowFunctionTests.test_subquery_row_range_rank",
                        "migrations.test_operations.OperationTests.test_alter_fk_non_fk",
                        "migrations.test_operations.OperationTests"
                        ".test_alter_field_reloads_state_on_fk_with_to_field_target_changes",
                        "model_fields.test_integerfield.PositiveIntegerFieldTests.test_negative_values",
                    }
                }
            )
        if self.connection.tidb_version < (6, 3):
            skips.update(
                {
                    "tidb_before_63": {
                        "tidb.test_tidb_auto_random.TiDBAutoRandomMigrateTests"
                        ".test_create_table_explicit_auto_random_field_with_shard_bits_and_range",
                        "tidb.test_tidb_auto_random.TiDBAutoRandomMigrateTests"
                        ".test_create_table_explicit_auto_random_field_with_range",
                    }
                }
            )
        if self.connection.tidb_version < (6, 6):
            skips.update(
                {
                    "tidb_before_66": {
                        "fixtures_regress.tests.TestFixtures.test_loaddata_raises_error_when_fixture_has_invalid_foreign_key",
                        "migrations.test_operations.OperationTests.test_autofield__bigautofield_foreignfield_growth",
                        "migrations.test_operations.OperationTests.test_smallfield_autofield_foreignfield_growth",
                        "migrations.test_operations.OperationTests.test_smallfield_bigautofield_foreignfield_growth",
                        "migrations.test_commands.MigrateTests.test_migrate_syncdb_app_label",
                        "migrations.test_commands.MigrateTests.test_migrate_syncdb_deferred_sql_executed_with_schemaeditor",
                        "schema.tests.SchemaTests.test_rename_column_renames_deferred_sql_references",
                        "schema.tests.SchemaTests.test_rename_table_renames_deferred_sql_references",
                        "migrations.test_commands.MigrateTests.test_migrate_syncdb_installed_truncated_db_model",
                        "migrations.test_operations.OperationTests.test_rename_model_with_self_referential_fk_collect_sql",
                    }
                }
            )
        if self.connection.tidb_version < (7, 2):
            skips.update(
                {
                    "tidb_before_72": {
                        # TiDB support CHECK constraint from v7.2
                        # https://github.com/pingcap/tidb/issues/41711
                        "migrations.test_operations.OperationTests.test_create_model_constraint_percent_escaping",
                    }
                }
            )
        if self.connection.tidb_version < (8, 5, 4):
            skips.update(
                {
                    "tidb_before_854": {
                        # https://github.com/pingcap/tidb/issues/52350
                        "backends.mysql.test_introspection.TestCrossDatabaseRelations.test_omit_cross_database_relations",
                    }
                }
            )
        # TiDB X has calendar-based versions, which compare newer than (9,),
        # but TiDB X CLOUD.202603.20 is not affected.
        if not self.connection.is_tidb_x and self.connection.tidb_version >= (9,):
            skips.update(
                {
                    "tidb_9_and_later": {
                        # information_schema compares table names case
                        # sensitively although lower_case_table_names is 2.
                        # https://github.com/pingcap/tidb/issues/74289
                        "migrations.test_commands.MigrateTests.test_migrate_fake_initial_case_insensitive",
                    }
                }
            )
        if django.VERSION >= (6, 1) and not self.supports_json_null_default:
            skips.update(
                {
                    # JSONNullDefaultModel isn't created in the test database
                    # (see tidb_settings.py).
                    "json_null_default": {
                        "model_fields.test_jsonfield.JSONNullTests.test_default",
                        "model_fields.test_jsonfield.JSONNullTests.test_custom_jsonnull_encoder",
                    },
                }
            )
        if "ONLY_FULL_GROUP_BY" in self.connection.sql_mode:
            skips.update(
                {
                    "GROUP BY cannot contain nonaggregated column when "
                    "ONLY_FULL_GROUP_BY mode is enabled on TiDB.": {
                        "aggregation.tests.AggregateTestCase.test_group_by_nested_expression_with_params",
                    },
                }
            )
        if not self.supports_foreign_keys:
            skips.update(
                {
                    # Django does not check if the database supports foreign keys.
                    "django42_db_unsupport_foreign_keys": {
                        "inspectdb.tests.InspectDBTestCase.test_same_relations",
                    },
                }
            )
        return skips

    @cached_property
    def update_can_self_select(self):
        return True

    @cached_property
    def can_introspect_foreign_keys(self):
        return self.connection.tidb_version >= (6, 6)

    # Only used for the CHECK constraints of field types, such as the ones on
    # PositiveIntegerField. TiDB accepts them even when it doesn't enforce
    # them, and Django reads this feature in places that can't query the
    # database (for example, Field.db_parameters() in a SimpleTestCase).
    supports_column_check_constraints = True

    @cached_property
    def supports_expression_defaults(self):
        # TiDB has limited support for default value expressions
        # https://docs.pingcap.com/tidb/dev/data-type-default-values#specify-expressions-as-default-values
        return True

    @cached_property
    def supports_table_check_constraints(self):
        # TiDB < 7.2 ignores CHECK constraints. TiDB >= 7.2 enforces them only
        # if the global variable tidb_enable_check_constraint is ON (OFF by
        # default); otherwise it doesn't create them and only emits a warning.
        # https://docs.pingcap.com/tidb/stable/constraints#check
        if self.connection.tidb_version < (7, 2):
            return False
        return self.connection.mysql_server_data["tidb_enable_check_constraint"]

    @cached_property
    def can_introspect_check_constraints(self):
        return False

    @cached_property
    def has_select_for_update_skip_locked(self):
        return False

    @cached_property
    def has_select_for_update_of(self):
        # FOR UPDATE OF accepts table aliases since TiDB v8.5.6.
        # https://github.com/pingcap/tidb/issues/63035
        return self.connection.tidb_version >= (8, 5, 6)

    @cached_property
    def supports_explain_analyze(self):
        return True

    @cached_property
    def supported_explain_formats(self):
        return {"TRADITIONAL", "ROW", "BRIEF", "DOT", "TIDB_JSON"}

    @cached_property
    def supports_json_field(self):
        return self.connection.tidb_version >= (6, 3)

    @cached_property
    def can_introspect_json_field(self):
        return self.supports_json_field and self.can_introspect_check_constraints

    @cached_property
    def supports_index_column_ordering(self):
        return False

    @cached_property
    def supports_expression_indexes(self):
        return self.connection.tidb_version >= (5, 1)
