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

"""Tests for metashade.std.procedural.gabor module."""

from metashade.util.testing import ctx_cls_hgo
from metashade.std.procedural import gabor


class TestGaborNoise:
    @ctx_cls_hgo
    def test_std_procedural_gabor_gabor2d(self, ctx_cls):
        """Test gabor2d generates valid code across HLSL, GLSL, and OSL."""
        with ctx_cls(dummy_entry_point=True) as sh:
            # OSL has no built-in 2-component vector; gabor2d only reads
            # x and y, so a Float2 struct suffices outside MaterialX.
            if not hasattr(sh, 'Float2'):
                sh.struct('Float2')(x=sh.Float, y=sh.Float)
            sh.instantiate(gabor.gabor2d)

    @ctx_cls_hgo
    def test_std_procedural_gabor_gabor3d(self, ctx_cls):
        """Test gabor3d generates valid code across HLSL, GLSL, and OSL."""
        with ctx_cls(dummy_entry_point=True) as sh:
            sh.instantiate(gabor.gabor3d)
