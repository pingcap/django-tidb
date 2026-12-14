#!/bin/bash
# Copyright 2021 PingCAP, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# See the License for the specific language governing permissions and
# limitations under the License.

set -x -o pipefail

# Disable buffering, so that the logs stream through.
export PYTHONUNBUFFERED=1

export DJANGO_TESTS_DIR="django_tests_dir"
mkdir -p $DJANGO_TESTS_DIR

pip3 install -e .
git init -q $DJANGO_TESTS_DIR/django && git -C $DJANGO_TESTS_DIR/django fetch --depth 1 https://github.com/django/django.git "${DJANGO_VERSION:=main}" && git -C $DJANGO_TESTS_DIR/django checkout -q FETCH_HEAD
cp tidb_settings.py $DJANGO_TESTS_DIR/django/tidb_settings.py
cp tidb_settings.py $DJANGO_TESTS_DIR/django/tests/tidb_settings.py
mkdir -p $DJANGO_TESTS_DIR/django/tests/tidb && cp -R ./tests/tidb/. $DJANGO_TESTS_DIR/django/tests/tidb
mkdir -p $DJANGO_TESTS_DIR/django/tests/tidb_field_defaults && cp -R ./tests/tidb_field_defaults/. $DJANGO_TESTS_DIR/django/tests/tidb_field_defaults

cd $DJANGO_TESTS_DIR/django && pip3 install -e . && pip3 install -r tests/requirements/py3.txt && pip3 install -r tests/requirements/mysql.txt; cd ../../
cd $DJANGO_TESTS_DIR/django/tests

# DJANGO_VERSION is a branch, a tag or a full commit hash of django/django.
# git fetch above sets it to main if it is empty, so that the latest commit of
# Django's main branch is tested.
# Show which Django commit is tested: DJANGO_VERSION can be a branch, such as
# main. Keep this below line 31: the vector job in ci.yml inserts lines after
# lines 27 and 31.
DJANGO_COMMIT="$(git -C .. log -1 --format='%H (%cs)')"
echo "Django $DJANGO_VERSION: $DJANGO_COMMIT"
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
   echo "Django \`$DJANGO_VERSION\`: $DJANGO_COMMIT" >> "$GITHUB_STEP_SUMMARY"
fi

# Keep the test databases between test apps (--keepdb), so that the tables of
# the contrib apps aren't created again for every app. TiDB before v8.2.0
# runs DDL statements slowly (#119).
# multiple_database expects the content types to have the same IDs in the
# default and other databases, which is no longer true once other apps have
# used the databases, so it gets new test databases.
# The first app also gets new test databases, so that a run doesn't reuse the
# tables that an earlier run (for example on a local TiDB) left behind.
FRESH_DB_APPS=" multiple_database "

# Stop at the first failing test app, unless DJANGO_TEST_FAIL_FAST=0. Then
# run every test app, list the failing ones at the end and exit with 1.
EXIT_STATUS=0
FAILED_APPS=()
FIRST_APP=1
for DJANGO_TEST_APP in $DJANGO_TEST_APPS
do
   KEEPDB="--keepdb"
   if [[ $FIRST_APP -eq 1 || "$FRESH_DB_APPS" == *" $DJANGO_TEST_APP "* ]]; then
      KEEPDB=""
   fi
   FIRST_APP=0
   STATUS=0
   python3 runtests.py $DJANGO_TEST_APP --noinput $KEEPDB --settings tidb_settings || STATUS=$?
   if [[ $STATUS -ne 0 ]]; then
      if [[ "${DJANGO_TEST_FAIL_FAST:-1}" != 0 ]]; then
         exit $STATUS
      fi
      EXIT_STATUS=1
      FAILED_APPS+=("$DJANGO_TEST_APP")
   fi
done
if [[ ${#FAILED_APPS[@]} -gt 0 ]]; then
   { set +x; } 2>/dev/null
   echo "Failed test apps: ${FAILED_APPS[*]}"
   if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
      {
         echo "### Failed test apps"
         echo
         printf -- '- %s\n' "${FAILED_APPS[@]}"
      } >> "$GITHUB_STEP_SUMMARY"
   fi
fi
exit $EXIT_STATUS
