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

from __future__ import annotations

"""
Test for MaterialX function acquisition and wrapper generation.
"""

import pytest

# Skip if MaterialX is not installed
mx = pytest.importorskip("MaterialX")

from metashade.mtlx.mtlx_reflection import (
    acquire_function,
    acquire_library_functions,
    resolve_include_path,
)


class TestAcquireFunction:
    """Tests for acquiring MaterialX functions into Metashade."""
    
    def test_acquire_library_functions(self, aswf_lib_doc: mx.Document):
        """Verify we can acquire all library functions."""
        from io import StringIO
        from metashade.targets.glsl import frag
        
        # Create generator without file output
        out = StringIO()
        sh = frag.Generator(out, glsl_version='')
        
        functions = acquire_library_functions(sh, aswf_lib_doc, target="genglsl")
        
        assert len(functions) > 50, (
            f"Expected >50 functions, got {len(functions)}"
        )
        
        # Verify fractal3d_float was acquired
        assert "mx_fractal3d_float" in functions
        assert hasattr(sh, "mx_fractal3d_float")
    
    def test_acquire_single_function(self, aswf_lib_doc: mx.Document):
        """Test acquiring a single function."""
        from io import StringIO
        from metashade.targets.glsl import frag
        
        # Create generator without file output
        out = StringIO()
        sh = frag.Generator(out, glsl_version='')
        
        # Find the fractal3d implementation
        impl = None
        for i in aswf_lib_doc.getImplementations():
            if i.getAttribute("function") == "mx_fractal3d_float":
                impl = i
                break
        
        assert impl is not None
        
        func = acquire_function(sh, impl)
        assert func is not None
        assert func._name == "mx_fractal3d_float"
        assert hasattr(sh, "mx_fractal3d_float")


class TestResolveIncludePath:
    """Tests for library-rooted MaterialX #include path resolution."""

    def test_pbrlib_and_stdlib_impls(self, aswf_lib_doc: mx.Document):
        """Stock pbrlib and stdlib impls resolve relative to the data root."""
        impls = {
            (i.getTarget(), i.getAttribute("function")): i
            for i in aswf_lib_doc.getImplementations()
        }

        conductor = impls[("genglsl", "mx_conductor_bsdf")]
        assert resolve_include_path(conductor) == (
            "libraries/pbrlib/genglsl/mx_conductor_bsdf.glsl"
        )

        fractal = impls[("genglsl", "mx_fractal3d_float")]
        assert resolve_include_path(fractal) == (
            "libraries/stdlib/genglsl/mx_fractal3d_float.glsl"
        )

    def test_normalizes_parent_traversal(self, tmp_path):
        """Parent-directory '..' segments in file attributes are collapsed."""
        doc = mx.createDocument()
        impl = doc.addImplementation("IM_test_parent_traversal")
        impl.setAttribute("file", "../genglsl/mx_image_float.glsl")
        impl.setSourceUri(
            str(tmp_path / "libraries" / "stdlib" / "genmsl" / "impl.mtlx")
        )

        search_path = mx.FileSearchPath(str(tmp_path))
        assert resolve_include_path(impl, search_path=search_path) == (
            "libraries/stdlib/genglsl/mx_image_float.glsl"
        )

    def test_custom_checkout_fallback(self, tmp_path):
        """Libraries outside search_path fall back to anchoring at 'libraries'."""
        doc = mx.createDocument()
        impl = doc.addImplementation("IM_test_fallback")
        impl.setAttribute("file", "mx_conductor_bsdf.glsl")
        impl.setSourceUri(
            str(tmp_path / "custom_mtlx" / "libraries" / "pbrlib" / "genglsl" / "impl.mtlx")
        )

        empty_search_path = mx.FileSearchPath()
        assert resolve_include_path(impl, search_path=empty_search_path) == (
            "libraries/pbrlib/genglsl/mx_conductor_bsdf.glsl"
        )

    def test_empty_source_uri_returns_bare_file(self):
        """In-memory implementations without a source URI preserve the file attribute."""
        doc = mx.createDocument()
        impl = doc.addImplementation("IM_test_in_memory")
        impl.setAttribute("file", "mx_custom.glsl")
        assert resolve_include_path(impl) == "mx_custom.glsl"
