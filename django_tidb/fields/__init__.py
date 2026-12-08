from django.db.models import BigAutoField
from django.core import checks

__all__ = [
    "BigAutoRandomField",
]


class BigAutoRandomField(BigAutoField):
    def __init__(
        self,
        verbose_name=None,
        name=None,
        shard_bits=5,
        range=64,
        **kwargs,
    ):
        self.shard_bits, self.range = shard_bits, range
        super().__init__(verbose_name, name, **kwargs)

    def get_internal_type(self):
        return "BigAutoRandomField"

    def check(self, **kwargs):
        errors = [*self._check_range(), *self._check_shard_bits()]
        if errors:
            # The database checks call db_type(), which raises ValueError for
            # these values. Report the errors above instead.
            kwargs.pop("databases", None)
        return [*super().check(**kwargs), *errors]

    def _check_shard_bits(self):
        if self.shard_bits is None:
            return [
                checks.Error(
                    "BigAutoRandomField must define a 'shard_bits' attribute.",
                    obj=self,
                )
            ]
        if (
            not isinstance(self.shard_bits, int)
            or isinstance(self.shard_bits, bool)
            or not 1 <= self.shard_bits <= 15
        ):
            return [
                checks.Error(
                    "BigAutoRandomField 'shard_bits' attribute must be an integer between 1 and 15.",
                    obj=self,
                )
            ]
        return []

    def _check_range(self):
        if self.range is None:
            return [
                checks.Error(
                    "BigAutoRandomField must define a 'range' attribute.",
                    obj=self,
                )
            ]
        if (
            not isinstance(self.range, int)
            or isinstance(self.range, bool)
            or not 32 <= self.range <= 64
        ):
            return [
                checks.Error(
                    "BigAutoRandomField 'range' attribute must be an integer between 32 and 64.",
                    obj=self,
                )
            ]
        return []

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        if self.shard_bits is not None:
            kwargs["shard_bits"] = self.shard_bits
        if self.range is not None:
            kwargs["range"] = self.range
        return name, path, args, kwargs

    def db_type(self, connection):
        # The values are put into the DDL as they are, so accept only integers
        # (bool is a subclass of int). The system checks don't cover the
        # fields in migration files.
        for name in ("shard_bits", "range"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(
                    "BigAutoRandomField '%s' must be an integer, not %r."
                    % (name, value)
                )
        if connection.tidb_version < (6, 3):
            # TiDB < 6.3 doesn't support define AUTO_RANDOM with range
            return "bigint AUTO_RANDOM(%d)" % self.shard_bits
        return "bigint AUTO_RANDOM(%d, %d)" % (self.shard_bits, self.range)
