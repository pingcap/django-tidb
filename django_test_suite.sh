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
git clone --depth 1  --branch $DJANGO_VERSION https://github.com/django/django.git $DJANGO_TESTS_DIR/django
cp tidb_settings.py $DJANGO_TESTS_DIR/django/tidb_settings.py
cp tidb_settings.py $DJANGO_TESTS_DIR/django/tests/tidb_settings.py
mkdir -p $DJANGO_TESTS_DIR/django/tests/tidb && cp -R ./tests/tidb/. $DJANGO_TESTS_DIR/django/tests/tidb
mkdir -p $DJANGO_TESTS_DIR/django/tests/tidb_field_defaults && cp -R ./tests/tidb_field_defaults/. $DJANGO_TESTS_DIR/django/tests/tidb_field_defaults

cd $DJANGO_TESTS_DIR/django && pip3 install -e . && pip3 install -r tests/requirements/py3.txt && pip3 install -r tests/requirements/mysql.txt; cd ../../
cd $DJANGO_TESTS_DIR/django/tests

# Stop at the first failing test app, unless DJANGO_TEST_FAIL_FAST=0. Then
# run every test app, list the failing ones at the end and exit with 1.
EXIT_STATUS=0
FAILED_APPS=()
for DJANGO_TEST_APP in $DJANGO_TEST_APPS
do
   STATUS=0
   python3 runtests.py $DJANGO_TEST_APP --noinput --settings tidb_settings || STATUS=$?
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
