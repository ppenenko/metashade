# Copyright 2026 Pavlo Penenko
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests for metashade.std.procedural.distance module."""

from metashade.util.testing import ctx_cls_hg, ctx_cls_hgo
from metashade.std.procedural import distance


class TestDistance2d:
    # 2D distance metrics use Float2, which OSL lacks outside MaterialX.

    @ctx_cls_hg
    def test_std_procedural_distance_euclidean_sq_2d(self, ctx_cls):
        """Test distance_euclidean_sq_2d generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance.distance_euclidean_sq_2d)

    @ctx_cls_hg
    def test_std_procedural_distance_euclidean_2d(self, ctx_cls):
        """Test distance_euclidean_2d generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance.distance_euclidean_2d)

    @ctx_cls_hg
    def test_std_procedural_distance_manhattan_2d(self, ctx_cls):
        """Test distance_manhattan_2d generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance.distance_manhattan_2d)

    @ctx_cls_hg
    def test_std_procedural_distance_chebyshev_2d(self, ctx_cls):
        """Test distance_chebyshev_2d generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance.distance_chebyshev_2d)

    @ctx_cls_hg
    def test_std_procedural_distance_minkowski_2d(self, ctx_cls):
        """Test distance_minkowski_2d generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance.distance_minkowski_2d)


class TestDistance3d:
    @ctx_cls_hgo
    def test_std_procedural_distance_euclidean_sq_3d(self, ctx_cls):
        """Test distance_euclidean_sq_3d generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance.distance_euclidean_sq_3d)

    @ctx_cls_hgo
    def test_std_procedural_distance_euclidean_3d(self, ctx_cls):
        """Test distance_euclidean_3d generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance.distance_euclidean_3d)

    @ctx_cls_hgo
    def test_std_procedural_distance_manhattan_3d(self, ctx_cls):
        """Test distance_manhattan_3d generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance.distance_manhattan_3d)

    @ctx_cls_hgo
    def test_std_procedural_distance_chebyshev_3d(self, ctx_cls):
        """Test distance_chebyshev_3d generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance.distance_chebyshev_3d)

    @ctx_cls_hgo
    def test_std_procedural_distance_minkowski_3d(self, ctx_cls):
        """Test distance_minkowski_3d generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance.distance_minkowski_3d)


class TestDistanceModule:
    @ctx_cls_hg
    def test_std_procedural_distance_all(self, ctx_cls):
        """Test instantiating the full distance module and calling metrics."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(distance)
            with sh.function('eval_all_distances', sh.Float)(
                a2=sh.Float2, b2=sh.Float2,
                a3=sh.Float3, b3=sh.Float3,
                p=sh.Float,
            ):
                sh.total = sh.distance_euclidean_sq_2d(a=sh.a2, b=sh.b2)
                sh.total += sh.distance_euclidean_2d(a=sh.a2, b=sh.b2)
                sh.total += sh.distance_manhattan_2d(a=sh.a2, b=sh.b2)
                sh.total += sh.distance_chebyshev_2d(a=sh.a2, b=sh.b2)
                sh.total += sh.distance_minkowski_2d(a=sh.a2, b=sh.b2, p=sh.p)
                sh.total += sh.distance_euclidean_sq_3d(a=sh.a3, b=sh.b3)
                sh.total += sh.distance_euclidean_3d(a=sh.a3, b=sh.b3)
                sh.total += sh.distance_manhattan_3d(a=sh.a3, b=sh.b3)
                sh.total += sh.distance_chebyshev_3d(a=sh.a3, b=sh.b3)
                sh.total += sh.distance_minkowski_3d(a=sh.a3, b=sh.b3, p=sh.p)
                sh.return_(sh.total)
