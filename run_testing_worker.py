#!/usr/bin/env python3

# Copyright 2020 Google LLC.

# Use of this source code is governed by a BSD-style
# license that can be found in the LICENSE file or at
# https://developers.google.com/open-source/licenses/bsd

# NOTE: The code in this file is based on code from the
# googleapis/python-spanner-django project, licensed under BSD
#
# https://github.com/googleapis/python-spanner-django/blob/0544208d6f9ef81b290cf5c4ee304ba0ec0e95c4/run_testing_worker.py
#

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

import os
import subprocess

with open("django_test_apps.txt", "r") as file:
    all_apps = file.read().split("\n")

# Approximate seconds that the slowest apps take on TiDB before v8.2.0,
# measured in CI. Any other app is assumed to take DEFAULT_APP_SECONDS.
APP_SECONDS = {
    "migrations": 390,
    "schema": 280,
    "admin_views": 205,
    "queries": 190,
    "cache": 180,
    "auth_tests": 115,
    "prefetch_related": 90,
    "fixtures_regress": 85,
    "serializers": 65,
    "delete": 50,
}
DEFAULT_APP_SECONDS = 15


def app_seconds(app):
    return APP_SECONDS.get(app, DEFAULT_APP_SECONDS)


def split_apps(apps, count):
    """Split apps into count groups that take about the same time."""
    groups = [[] for _ in range(count)]
    seconds = [0] * count
    # Give each app, slowest first, to the group with the least time so far.
    for app in sorted(apps, key=app_seconds, reverse=True):
        i = seconds.index(min(seconds))
        groups[i].append(app)
        seconds[i] += app_seconds(app)
    # Keep the order of django_test_apps.txt within each group.
    return [[app for app in apps if app in group] for group in groups]


# DJANGO_TEST_SHARD=<index>/<count> (for example 1/2 or 2/2) runs the
# <index>-th of <count> groups of apps (counting from 1), so that CI can split
# the apps across parallel jobs. Without it, every app runs.
shard = os.environ.get("DJANGO_TEST_SHARD")
if shard:
    index, count = (int(n) for n in shard.split("/"))
    all_apps = split_apps(all_apps, count)[index - 1]

print("test apps: ", all_apps)

if not all_apps:
    exit()

# Pass the apps in the environment instead of building a shell command, so
# no value is ever parsed by a shell.
result = subprocess.run(
    ["bash", "./django_test_suite.sh"],
    env={**os.environ, "DJANGO_TEST_APPS": " ".join(all_apps)},
)
exit(result.returncode)
