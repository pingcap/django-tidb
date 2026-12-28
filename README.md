# TiDB dialect for Django

![PyPI](https://img.shields.io/pypi/v/django-tidb)
![PyPI - Python Version](https://img.shields.io/pypi/pyversions/django-tidb)
![PyPI - Downloads](https://img.shields.io/pypi/dw/django-tidb)
[![.github/workflows/ci.yml](https://github.com/pingcap/django-tidb/actions/workflows/ci.yml/badge.svg)](https://github.com/pingcap/django-tidb/actions/workflows/ci.yml)

This adds compatibility for [TiDB](https://github.com/pingcap/tidb) to Django.

## Installation Guide

### Prerequisites

Before installing django-tidb, ensure you have a MySQL driver installed. You can choose either `mysqlclient`(recommended) or `pymysql`(at your own risk).

#### Install mysqlclient (Recommended)

Please refer to the [mysqlclient official guide](https://github.com/PyMySQL/mysqlclient#install)

#### Install pymysql (At your own risk)

> django-tidb has not been tested with pymysql

```bash
pip install pymysql
```

Then add the following code at the beginning of your Django's `settings.py`:

```python
import pymysql

pymysql.install_as_MySQLdb()
```

### Installing django-tidb

To install django-tidb, you need to select the version that corresponds with your Django version. Please refer to the table below for guidance:

> The patch release number of Django doesn't correspond to the patch release number of django-tidb. For example, django-tidb 6.0.x works with every Django 6.0.x. Use the latest patch release of each.

|django|django-tidb|install command|
|:----:|:---------:|:-------------:|
|v6.1.x|v6.1.x|`pip install 'django-tidb~=6.1.0'`|
|v6.0.x|v6.0.x|`pip install 'django-tidb~=6.0.0'`|
|v5.2.x|v5.2.x|`pip install 'django-tidb~=5.2.0'`|
|v5.1.x|v5.1.x|`pip install 'django-tidb~=5.1.0'`|
|v5.0.x|v5.0.x|`pip install 'django-tidb~=5.0.0'`|
|v4.2.x|v4.2.x|`pip install 'django-tidb~=4.2.0'`|
|v4.1.x|v4.1.x|`pip install 'django-tidb~=4.1.0'`|
|v3.2.x|v3.2.x|`pip install 'django-tidb~=3.2.0'`|

## Usage

Set `'ENGINE': 'django_tidb'` in your settings to this:

```python
import os

DATABASES = {
    'default': {
        'ENGINE': 'django_tidb',
        'NAME': 'django',
        'USER': os.environ['TIDB_USER'],
        'PASSWORD': os.environ['TIDB_PASSWORD'],
        'HOST': os.environ['TIDB_HOST'],
        'PORT': 4000,
    },
}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
```

> **Note**
>
> Connect with a dedicated database user that has only the privileges your application needs, not `root`. Keep the password out of `settings.py`, for example in an environment variable as shown above.

- [Connecting over TLS](#connecting-over-tls)
- [AUTO_RANDOM](#using-auto_random)
- [AUTO_ID_CACHE](#using-auto_id_cache)
- [TTL](#using-ttl)
- [Vector (Beta)](#vector-beta)

### Connecting over TLS

Use TLS when the connection to TiDB leaves the local host. TiDB Cloud Starter and Essential require TLS for public endpoint connections. With mysqlclient, set `ssl_mode` and the CA certificate in `OPTIONS`:

```python
DATABASES = {
    'default': {
        'ENGINE': 'django_tidb',
        ...
        'OPTIONS': {
            'ssl_mode': 'VERIFY_IDENTITY',
            'ssl': {'ca': '/etc/ssl/certs/ca-certificates.crt'},
        },
    },
}
```

`VERIFY_IDENTITY` encrypts the connection and also checks that the server certificate is valid for the host name. The CA certificate path depends on your OS (for example `/etc/ssl/cert.pem` on macOS).

For TiDB Cloud Dedicated, download the cluster's CA certificate from the TiDB Cloud console and set it as `ca` instead of the system CA bundle.

For details, see [TLS Connections to TiDB Cloud Starter or Essential](https://docs.pingcap.com/tidbcloud/secure-connections-to-serverless-clusters/) and [TLS Connections to TiDB Cloud Dedicated](https://docs.pingcap.com/tidbcloud/tidb-cloud-tls-connect-to-dedicated/).


### Using `AUTO_RANDOM`

[`AUTO_RANDOM`](https://docs.pingcap.com/tidb/stable/auto-random) is a feature in TiDB that generates unique IDs for a table automatically. It is similar to `AUTO_INCREMENT`, but it can avoid write hotspot in a single storage node caused by TiDB assigning consecutive IDs. It also has some restrictions, please refer to the [documentation](https://docs.pingcap.com/tidb/stable/auto-random#restrictions).

To use `AUTO_RANDOM` in Django, you can do it in either of the following two ways:

1. Declare globally in `settings.py` as shown below, it will affect all models:

    ```python
    DEFAULT_AUTO_FIELD = 'django_tidb.fields.BigAutoRandomField'
    ```

2. Manually declare it in the model as shown below:

    ```python
    from django_tidb.fields import BigAutoRandomField

    class MyModel(models.Model):
        id = BigAutoRandomField(primary_key=True)
        title = models.CharField(max_length=200)
    ```

`BigAutoRandomField` is a subclass of `BigAutoField`, it can only be used for primary key and its behavior can be controlled by setting the parameters `shard_bits` and `range`. For detailed information, please refer to the [documentation](https://docs.pingcap.com/tidb/stable/auto-random#basic-concepts).

`shard_bits` and `range` must be integers, such as `5`, not strings such as `"5"`. Django records the values in migration files as written, so if a migration file has them as strings, change them to integers there too.

Migrate from `AUTO_INCREMENT` to `AUTO_RANDOM`:

1. Check if the original column is `BigAutoField(bigint)`, if not, migrate it to `BigAutoField(bigint)` first.
2. In the database configuration (`settings.py`), define [`SET @@tidb_allow_remove_auto_inc = ON`](https://docs.pingcap.com/tidb/stable/system-variables#tidb_allow_remove_auto_inc-new-in-v2118-and-v304) in the `init_command`. You can remove it after completing the migration.

    ```python
    # settings.py
    DATABASES = {
        'default': {
            'ENGINE': 'django_tidb',
            ...
            'OPTIONS': {
                'init_command': 'SET @@tidb_allow_remove_auto_inc = ON',
            }

        }
    }
    ```

3. Finally, migrate it to `BigAutoRandomField(bigint)`.

> **Note**
>
> `AUTO_RANDOM` is supported after TiDB v3.1.0, and only support define with `range` after v6.3.0, so `range` will be ignored if TiDB version is lower than v6.3.0

### Using `AUTO_ID_CACHE`

[`AUTO_ID_CACHE`](https://docs.pingcap.com/tidb/stable/auto-increment#auto_id_cache) allows users to set the cache size for allocating auto-increment IDs. TiDB guarantees that `AUTO_INCREMENT` values are monotonic (always increasing) on a per-server basis, but the value may appear to jump dramatically if an `INSERT` is performed against another TiDB server, because each server has its own cache, whose size is controlled by `AUTO_ID_CACHE`. TiDB v6.4.0 introduced a centralized auto-increment ID allocating service: setting `AUTO_ID_CACHE` to `1` when creating a table enables [*MySQL compatibility mode*](https://docs.pingcap.com/tidb/stable/auto-increment#mysql-compatibility-mode) without losing performance.

To use `AUTO_ID_CACHE` in Django, you can specify `tidb_auto_id_cache` in the model's `Meta` class as shown below when creating a new table:

```python
class MyModel(models.Model):
    title = models.CharField(max_length=200)

    class Meta:
        tidb_auto_id_cache = 1
```

But there are some limitations:

- `tidb_auto_id_cache` can only affect the table creation, after that it will be ignored even if you change it.
- `tidb_auto_id_cache` only affects the `AUTO_INCREMENT` column.
- `tidb_auto_id_cache` must be an integer, such as `1`, not a string such as `"1"`. Django records the value in migration files as written, so if a migration file has it as a string, change it to an integer there too.

### Using `TTL`

[TTL (time to live)](https://docs.pingcap.com/tidb/stable/time-to-live) lets TiDB delete old rows of a table automatically. To set it, add a `TTL` to `Meta.constraints` of the model:

```python
from datetime import timedelta

from django.db import models
from django_tidb.constraints import TTL

class Event(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            TTL(
                field="created_at",
                expire_after=timedelta(days=90),
                name="event_ttl",
            ),
        ]
```

- `field`: the name of one `DateTimeField` or `DateField`. Rows where it is `NULL` don't expire.
- `expire_after`: a `timedelta` of whole seconds. A row expires this long after the value of `field`. Use `timedelta(0)` if the field holds the time when the row expires.
- `name`: required by Django. TiDB doesn't store it.
- `enabled`: set it to `False` to keep the TTL but stop deleting rows. The default is `True`.

To add, change or remove the TTL of an existing table, edit the model and run `makemigrations` and `migrate`.

> **Warning**
>
> Adding a TTL to an existing table makes the rows that are already older than `expire_after` expire at once, and reversing the migration doesn't bring them back. To check which rows are affected first, add the TTL with `enabled=False` and change it to `True` in a later migration.

Before you use TTL, note the following:

- TiDB compares the values with the current time in its global time zone. Django stores datetimes in UTC when `USE_TZ = True`, so `SELECT @@global.time_zone, @@global.system_time_zone` must also show UTC. Otherwise, rows are deleted too early or too late. For example, they are deleted 9 hours too early if TiDB uses `Asia/Tokyo`.
- TiDB deletes the rows in the background, some time after they expire. Until then, queries still return them.
- TiDB deletes the rows itself, so Django doesn't send signals such as `post_delete` and doesn't apply `on_delete`.
- A table that a foreign key refers to can't have a TTL, including one with a `ManyToManyField` or a foreign key to itself. `manage.py check` and `manage.py migrate` report this as `django_tidb.E008`.
- Changing the TTL removes it and adds it again, so a `TTL_JOB_INTERVAL` that you set with SQL goes back to its default.
- Other databases ignore the TTL.

### Vector (Beta)

TiDB supports the vector data type on TiDB Cloud, and on TiDB Self-Managed from v8.4.0 (experimental). See [Vector Search Overview](https://docs.pingcap.com/tidb/stable/vector-search-overview/).

`VectorField` is still in beta, and the API may change in the future.

To use `VectorField` in Django, you need to install `django-tidb` with `vector` extra:

```bash
pip install 'django-tidb[vector]'
```

Then you can use `VectorField` in your model:

```python
from django.db import models
from django_tidb.fields.vector import VectorField

class Test(models.Model):
    embedding = VectorField(dimensions=3)
```

You can also add an HNSW vector index when creating the table. For more information, see [Vector Search Index](https://docs.pingcap.com/tidb/stable/vector-search-index/).
A vector index is built on TiFlash, so the cluster needs a TiFlash node. django-tidb sets a TiFlash replica for the table (`ALTER TABLE ... SET TIFLASH REPLICA 1`) before it creates the index.

```python
from django_tidb.fields.vector import L2Distance, VectorField, VectorIndex

class Test(models.Model):
    embedding = VectorField(dimensions=3)
    class Meta:
        indexes = [
            VectorIndex(L2Distance("embedding"), name='idx_l2'),
        ]
```

#### Create a record

```python
Test.objects.create(embedding=[1, 2, 3])
```

#### Get instances with vector field

TiDB supports the following vector distance functions:

- `L1Distance`
- `L2Distance`
- `CosineDistance`
- `NegativeInnerProduct`

They can be imported from `django_tidb.fields.vector`. See [Vector Functions and Operators](https://docs.pingcap.com/tidb/stable/vector-search-functions-and-operators/).

Get instances with vector field and calculate distance to a given vector:

```python
from django_tidb.fields.vector import CosineDistance

Test.objects.annotate(distance=CosineDistance('embedding', [3, 1, 2]))
```

Get instances with vector field and calculate distance to a given vector, and filter by distance:

```python
Test.objects.alias(distance=CosineDistance('embedding', [3, 1, 2])).filter(distance__lt=5)
```

## System checks

`manage.py check` reports these errors of django-tidb, in addition to [the ones of Django](https://docs.djangoproject.com/en/dev/ref/checks/). To silence one, add its ID to [`SILENCED_SYSTEM_CHECKS`](https://docs.djangoproject.com/en/dev/ref/settings/#silenced-system-checks).

- `django_tidb.E001`: `BigAutoRandomField` must define a `shard_bits` attribute.
- `django_tidb.E002`: `BigAutoRandomField` `shard_bits` attribute must be an integer between 1 and 15.
- `django_tidb.E003`: `BigAutoRandomField` must define a `range` attribute.
- `django_tidb.E004`: `BigAutoRandomField` `range` attribute must be an integer between 32 and 64.
- `django_tidb.E005`: Vector dimensions must be in the range [1, 16000].
- `django_tidb.E006`: The `field` of a `TTL` isn't a date or datetime column.
- `django_tidb.E007`: A table can have only one TTL.
- `django_tidb.E008`: TiDB doesn't support TTL on a table that a foreign key refers to.

## Supported versions

- TiDB 6.5 and newer. CI tests the TiDB releases supported under the
  [TiDB release support policy](https://www.pingcap.com/tidb-release-support-policy/),
  and django-tidb supports the ones that pass. The minimum is raised some time
  after the oldest one reaches the end of its support (EOL). Connecting to an
  older TiDB raises `NotSupportedError`.
- TiDB Cloud (see [TiDB Cloud release notes](https://docs.pingcap.com/releases/tidb-cloud/)):
  - Starter, Essential instances created before June 30, 2026, and Dedicated
    report TiDB versions such as `v8.5.8`, the same as self-managed TiDB.
  - Premium and Essential instances created on or after June 30, 2026 run the
    TiDB X kernel, which reports calendar-based versions such as
    `CLOUD.202603.22`. TiDB X `CLOUD.202603.1` and newer is supported.
    django-tidb warns when it connects to an older TiDB X kernel.
- The `main` branch is tested against Django's `main` branch (Django 6.2 in
  development). For released Django versions, use the matching django-tidb
  release (see [Installing django-tidb](#installing-django-tidb)).
- Python 3.12 and newer, as required by Django's `main` branch.

## Test

The tests and lint use [uv](https://docs.astral.sh/uv/). Create your virtualenv with:

```bash
$ uv venv
$ source .venv/bin/activate
```

You can use the command `deactivate` to exit from the virtual environment.

### Start TiDB

The tests connect to TiDB at `127.0.0.1:4000` as `root` without a password (see `tidb_settings.py`; set `TIDB_HOST`, `TIDB_PORT`, `TIDB_USER` and `TIDB_PASSWORD` to use another server). Start a local cluster with the same script that CI uses:

```bash
$ .github/actions/setup-tidb/start-tidb.sh v8.5.8
```

The script starts PD, TiKV and TiDB with [`tiup playground`](https://docs.pingcap.com/tidb/stable/tiup-playground/) in the background and applies the TiDB settings the test suite needs. It installs TiUP first if `tiup` is not on your `PATH`, and it needs the `mysql` command-line client. The playground log is written to `/tmp/tiup-playground.log`.

The vector tests also need TiFlash. Pass the number of TiFlash nodes as the second argument:

```bash
$ .github/actions/setup-tidb/start-tidb.sh v8.5.8 1
```

To stop the cluster:

```bash
$ pkill -f "tiup playground"
```

### Run the tests

Run all integration tests:

```bash
$ python run_testing_worker.py
```

The tests run against the latest commit of Django's `main` branch, which is fetched into `django_tests_dir`. `django_test_suite.sh` prints the commit it tests. To test another branch, a tag or a full 40-character commit hash of [django/django](https://github.com/django/django), set `DJANGO_VERSION`, for example to a commit on Django's `main` branch:

```bash
$ DJANGO_VERSION=772fe0ac781c31cba6827337dcaeb7f08b7473b2 python run_testing_worker.py
```

On a `stable/X.Y.x` branch, the default is the Django release in `.github/django/requirements.txt`, the latest patch release of that Django series.

`run_testing_worker.py` runs every test app listed in `django_test_apps.txt`, one at a time. To run only some of them, call `django_test_suite.sh` with `DJANGO_TEST_APPS`:

```bash
$ DJANGO_TEST_APPS="basic delete" bash django_test_suite.sh
```

### Lint

The versions of the lint tools are in the `lint` dependency group in `pyproject.toml`, and Dependabot updates them:

```bash
$ uv pip install --group lint
$ flake8 --max-line-length 130 django_tidb tests *py
$ black --diff --check django_tidb tests *py
```

## Migrate from previous versions

Releases on PyPI before 3.0.0 are published from repository https://github.com/blacktear23/django_tidb. This repository is a new implementation and released under versions from 3.0.0. No backwards compatibility is ensured. The most significant points are:

- Engine name is `django_tidb` instead of `django_tidb.tidb`.

## Known issues

- TiDB before v6.6.0 does not support FOREIGN KEY constraints([#18209](https://github.com/pingcap/tidb/issues/18209)).
- TiDB enforces CHECK constraints only on v7.2.0 or later with the global variable [`tidb_enable_check_constraint`](https://docs.pingcap.com/tidb/stable/system-variables#tidb_enable_check_constraint-new-in-v720) set to `ON`. It is `OFF` by default, also on TiDB Cloud. Otherwise, Django doesn't create the `CheckConstraint`s in `Meta.constraints` and reports `models.W027`. Turning the variable on later doesn't add the constraints to tables that already exist.
- TiDB has limited support for default value expressions, please refer to the [documentation](https://docs.pingcap.com/tidb/dev/data-type-default-values#specify-expressions-as-default-values).
