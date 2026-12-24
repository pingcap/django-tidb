import numpy as np
from math import sqrt
from django.core import checks
from django.db import models
from django.db.utils import OperationalError
from django.test import SimpleTestCase, TestCase
from django.test.utils import isolate_apps
from django_tidb.fields.vector import (
    CosineDistance,
    L1Distance,
    L2Distance,
    NegativeInnerProduct,
    VectorField,
)

from .models import Document, DocumentExplicitDimension, DocumentWithAnnIndex


class VectorFieldCheckTests(SimpleTestCase):
    @isolate_apps("tidb_vector")
    def test_invalid_dimensions(self):
        class InvalidDimensions(models.Model):
            embedding = VectorField(dimensions=16001)

            class Meta:
                app_label = "tidb_vector"

        field = InvalidDimensions._meta.get_field("embedding")
        self.assertEqual(
            field.check(),
            [
                checks.Error(
                    "Vector dimensions must be in the range [1, 16000]",
                    obj=field,
                    id="django_tidb.E005",
                )
            ],
        )


class TiDBVectorFieldTests(TestCase):
    model = Document

    def test_create_get(self):
        obj = self.model.objects.create(
            content="test content",
            embedding=[1, 2, 3],
        )
        obj = self.model.objects.get(pk=obj.pk)
        self.assertTrue(np.array_equal(obj.embedding, np.array([1, 2, 3])))
        self.assertEqual(obj.embedding.dtype, np.float32)

    def test_get_with_different_dimension(self):
        self.model.objects.create(
            content="test content",
            embedding=[1, 2, 3],
        )
        with self.assertRaises(OperationalError) as cm:
            list(
                self.model.objects.annotate(
                    distance=CosineDistance("embedding", [3, 1, 2, 4])
                ).values_list("distance", flat=True)
            )
        self.assertIn("vectors have different dimensions", str(cm.exception))

    def create_documents(self):
        vectors = [[1, 1, 1], [2, 2, 2], [1, 1, 2]]
        for i, v in enumerate(vectors):
            self.model.objects.create(
                content=f"{i + 1}",
                embedding=v,
            )

    def test_l1_distance(self):
        self.create_documents()
        distance = L1Distance("embedding", [1, 1, 1])
        docs = self.model.objects.annotate(distance=distance).order_by("distance")
        self.assertEqual([d.content for d in docs], ["1", "3", "2"])
        self.assertEqual([d.distance for d in docs], [0, 1, 3])

    def test_l2_distance(self):
        self.create_documents()
        distance = L2Distance("embedding", [1, 1, 1])
        docs = self.model.objects.annotate(distance=distance).order_by("distance")
        self.assertEqual([d.content for d in docs], ["1", "3", "2"])
        self.assertEqual([d.distance for d in docs], [0, 1, sqrt(3)])

    def test_cosine_distance(self):
        self.create_documents()
        distance = CosineDistance("embedding", [1, 1, 1])
        docs = self.model.objects.annotate(distance=distance).order_by("distance")
        self.assertEqual([d.content for d in docs], ["1", "2", "3"])
        self.assertEqual([d.distance for d in docs], [0, 0, 0.05719095841793653])

    def test_negative_inner_product(self):
        self.create_documents()
        distance = NegativeInnerProduct("embedding", [1, 1, 1])
        docs = self.model.objects.annotate(distance=distance).order_by("distance")
        self.assertEqual([d.content for d in docs], ["2", "3", "1"])
        self.assertEqual([d.distance for d in docs], [-6, -4, -3])


class TiDBVectorFieldExplicitDimensionTests(TiDBVectorFieldTests):
    model = DocumentExplicitDimension


class TiDBVectorFieldWithAnnIndexTests(TiDBVectorFieldTests):
    model = DocumentWithAnnIndex
