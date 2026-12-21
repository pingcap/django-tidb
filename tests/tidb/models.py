from django.db import models
from django.db.models.functions import Now, Random

from django_tidb.fields import BigAutoRandomField


class Course(models.Model):
    name = models.CharField(max_length=100)


class BigAutoRandomModel(models.Model):
    value = BigAutoRandomField(primary_key=True)
    tag = models.CharField(max_length=100, blank=True, null=True)


class BigAutoRandomExplicitInsertModel(models.Model):
    value = BigAutoRandomField(primary_key=True)
    tag = models.CharField(max_length=100, blank=True, null=True)


class DBDefaultsFunction(models.Model):
    # Default value expressions that TiDB allows.
    # https://docs.pingcap.com/tidb/stable/data-type-default-values#specify-expressions-as-default-values
    number = models.DecimalField(max_digits=3, decimal_places=2, db_default=Random())
    created_at = models.DateTimeField(db_default=Now())
