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


def parse_tidb_version(server_info):
    """
    Return the TiDB version in `server_info` (the result of SELECT VERSION())
    as a tuple of integers, or None if it isn't a TiDB version string.

    For example:

    - "8.0.11-TiDB-v8.5.8" -> (8, 5, 8)
    - "5.7.25-TiDB-v5.2.0-alpha-385-g0f0b06ab5" -> (5, 2, 0)
    - "8.0.11-TiDB-CLOUD.202603.9" -> (202603, 9)

    TiDB X versions ("CLOUD.YYYYMM.x", see is_tidb_x_version()) are
    calendar-based, so compare them only with other TiDB X versions.
    """
    parts = server_info.split("-")
    if len(parts) < 3:
        return None
    version = parts[2].removeprefix("CLOUD.").lstrip("v")
    return tuple(int(x) for x in version.split("."))


def is_tidb_x_version(server_info):
    """
    Return True if `server_info` (the result of SELECT VERSION()) comes from
    the TiDB X kernel, which uses calendar-based versions
    ("CLOUD.YYYYMM.x") instead of semantic versions.

    For example:

    - "8.0.11-TiDB-CLOUD.202603.22" -> True (TiDB Cloud Essential, Premium)
    - "8.0.11-TiDB-v8.5.8" -> False (self-managed TiDB, TiDB Cloud Dedicated)
    - "8.0.11-TiDB-v8.5.3-serverless" -> False (TiDB Cloud Starter)
    """
    parts = server_info.split("-")
    return len(parts) >= 3 and parts[2].startswith("CLOUD.")
