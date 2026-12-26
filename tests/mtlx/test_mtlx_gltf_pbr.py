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

"""
Tests for the Metashade glTF PBR implementation.

``TestGltfPbr`` generates the BSDF source-code node and the
surfaceshader nodegraph through the test context (baseline diffing
via RefDiffer).
"""

from __future__ import annotations

import pytest

mx = pytest.importorskip("MaterialX")

from metashade.mtlx.util.testing import GlslTestContext, MtlxTestContext
from metashade.mtlx import gltf_pbr


class TestGltfPbr:
    """Metashade glTF PBR code generation."""

    _SUBDIR = "gltf_pbr"

    def test_generate(self, aswf_lib_doc):
        """Generate the glTF PBR BSDF + surfaceshader."""
        with GlslTestContext(
            base_name=gltf_pbr.FUNC_NAME,
            impl_only=False,
            subdir=self._SUBDIR,
        ) as glsl_ctx:
            gltf_pbr.generate_bsdf(glsl_ctx, aswf_lib_doc)

        ng_doc = gltf_pbr.generate_surfaceshader_nodegraph(aswf_lib_doc)

        with MtlxTestContext(
            gltf_pbr.SURFACESHADER_FILENAME, subdir=self._SUBDIR,
        ) as mtlx_ctx:
            mtlx_ctx.write(ng_doc)
