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

"""Tests for metashade.std.procedural.shaping module."""

from metashade.util.testing import ctx_cls_hgo
from metashade.std.procedural import shaping


class TestShapingFunctions:
    @ctx_cls_hgo
    def test_std_procedural_shaping_linear_step(self, ctx_cls):
        """Test linear_step generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.linear_step)

    @ctx_cls_hgo
    def test_std_procedural_shaping_smoothstep_quintic(self, ctx_cls):
        """Test smoothstep_quintic generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.smoothstep_quintic)

    @ctx_cls_hgo
    def test_std_procedural_shaping_remap(self, ctx_cls):
        """Test remap generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.remap)

    @ctx_cls_hgo
    def test_std_procedural_shaping_remap_unclamped(self, ctx_cls):
        """Test remap_unclamped generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.remap_unclamped)

    @ctx_cls_hgo
    def test_std_procedural_shaping_bias(self, ctx_cls):
        """Test bias generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.bias)

    @ctx_cls_hgo
    def test_std_procedural_shaping_gain(self, ctx_cls):
        """Test gain generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.gain)

    @ctx_cls_hgo
    def test_std_procedural_shaping_pulse(self, ctx_cls):
        """Test pulse generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.pulse)

    @ctx_cls_hgo
    def test_std_procedural_shaping_smooth_pulse(self, ctx_cls):
        """Test smooth_pulse generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.smooth_pulse)

    @ctx_cls_hgo
    def test_std_procedural_shaping_wave_triangle(self, ctx_cls):
        """Test wave_triangle generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.wave_triangle)

    @ctx_cls_hgo
    def test_std_procedural_shaping_wave_sawtooth(self, ctx_cls):
        """Test wave_sawtooth generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.wave_sawtooth)

    @ctx_cls_hgo
    def test_std_procedural_shaping_wave_square(self, ctx_cls):
        """Test wave_square generates and compiles cleanly."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping.wave_square)


class TestShapingModule:
    @ctx_cls_hgo
    def test_std_procedural_shaping_all(self, ctx_cls):
        """Test instantiating the full shaping module and calling functions."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(shaping)
            with sh.function('eval_all_shaping', sh.Float)(x=sh.Float):
                sh.total = sh.linear_step(edge0=0.2, edge1=0.8, x=sh.x)
                sh.total += sh.smoothstep_quintic(edge0=0.0, edge1=1.0, x=sh.x)
                sh.total += sh.remap(
                    x=sh.x, in_min=0.0, in_max=1.0, out_min=-1.0, out_max=1.0
                )
                sh.total += sh.remap_unclamped(
                    x=sh.x, in_min=0.0, in_max=1.0, out_min=-1.0, out_max=1.0
                )
                sh.total += sh.bias(x=sh.x, b=0.7)
                sh.total += sh.gain(x=sh.x, g=0.8)
                sh.total += sh.pulse(edge0=0.25, edge1=0.75, x=sh.x)
                sh.total += sh.smooth_pulse(
                    edge0=0.1, edge1=0.3, edge2=0.7, edge3=0.9, x=sh.x
                )
                sh.total += sh.wave_triangle(x=sh.x)
                sh.total += sh.wave_sawtooth(x=sh.x)
                sh.total += sh.wave_square(x=sh.x, duty=0.5)
                sh.return_(sh.total)
