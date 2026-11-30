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
    """
    parts = server_info.split("-")
    if len(parts) < 3:
        return None
    version = parts[2].removeprefix("CLOUD.").lstrip("v")
    return tuple(int(x) for x in version.split("."))
