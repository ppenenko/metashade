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
Tests for the Metashade Standard Surface implementation.

``TestStandardSurfaceDefault`` generates the BSDF source-code node and
the surfaceshader nodegraph through the test context (baseline diffing
via RefDiffer).

``TestStandardSurfacePink`` is a separate diagnostic override that
validates the surfaceshader override pipeline without any BSDF logic.
"""

from __future__ import annotations

import pytest

mx = pytest.importorskip("MaterialX")

from metashade.mtlx.mtlx_reflection import _build_params
from metashade.mtlx.dtypes import register_mtlx_closure_structs
from metashade.mtlx.util.testing import GlslTestContext, MtlxTestContext
from metashade.mtlx import standard_surface


_SURFACESHADER_NODEDEF = "ND_standard_surface_surfaceshader"


def _register_surfaceshader_struct(sh):
    """Register the ``surfaceshader`` struct so Metashade can emit it."""
    sh.struct('surfaceshader', emit=False)(
        color=sh.Float3,
        transparency=sh.Float3
    )


@pytest.fixture
def surfaceshader_nodedef(aswf_lib_doc: mx.Document):
    """Get the default-version Standard Surface nodedef."""
    nodedef = aswf_lib_doc.getNodeDef(_SURFACESHADER_NODEDEF)
    assert nodedef is not None, f"Could not find {_SURFACESHADER_NODEDEF}"
    return nodedef


class TestStandardSurfacePink:
    """Pink Standard Surface: validates the override pipeline.

    Directly overrides ``ND_standard_surface_surfaceshader`` with a
    source-code function that outputs constant hot-pink.  No ClosureData
    or BSDF nodes needed -- just verifies the plumbing.
    """

    _FUNC_NAME = "mx_metashade_standard_surface_surfaceshader"
    _SUBDIR = "standard_surface_pink"

    def test_generate_pink_surfaceshader(self, surfaceshader_nodedef):
        """Generate a hot-pink Standard Surface override."""
        ctx = GlslTestContext(
            base_name=self._FUNC_NAME,
            impl_only=True,
            subdir=self._SUBDIR,
        )

        with ctx as test_ctx:
            sh = test_ctx._sh

            register_mtlx_closure_structs(sh)
            _register_surfaceshader_struct(sh)

            params = _build_params(sh, surfaceshader_nodedef, self._FUNC_NAME)

            with sh.function(self._FUNC_NAME)(**params):
                sh.out_.color = [1.0, 0.0, 0.5]
                sh.out_.transparency = [0.0, 0.0, 0.0]

            test_ctx.add_node_impl(
                func_name=self._FUNC_NAME,
                mx_doc_string=(
                    "Pink diagnostic override for Standard Surface"
                ),
                nodedef_name=_SURFACESHADER_NODEDEF,
            )


class TestStandardSurface:
    """Metashade Standard Surface code generation.

    Parameterized over permutations: generates the BSDF source-code node
    and the surfaceshader nodegraph for each variant.  Both are written
    through the context and RefDiffer'd in CI.
    """

    @pytest.mark.parametrize("lobes", [
        pytest.param(
            standard_surface.LobeFlags(**{
                lobe.name: (bit >> i) & 1 == 1
                for i, lobe in enumerate(standard_surface.LOBES)
            }),
            id=(standard_surface.LobeFlags(**{
                lobe.name: (bit >> i) & 1 == 1
                for i, lobe in enumerate(standard_surface.LOBES)
            }).name_suffix.lstrip("_") or "full"),
        )
        for bit in range(2 ** len(standard_surface.LOBES))
    ])
    def test_generate(self, aswf_lib_doc, lobes):
        """Generate the Standard Surface BSDF + surfaceshader."""
        permutation = standard_surface.Permutation(aswf_lib_doc, lobes=lobes)
        subdir = ("standard_surface"
                  if not permutation.name_suffix
                  else "standard_surface_pruned")

        with GlslTestContext(
            base_name=permutation.func_name,
            impl_only=False,
            subdir=subdir,
        ) as glsl_ctx:
            permutation.generate_bsdf(glsl_ctx, aswf_lib_doc)

        ng_doc = permutation.generate_surfaceshader_nodegraph()

        with MtlxTestContext(
            permutation.surfaceshader_filename, subdir=subdir,
        ) as mtlx_ctx:
            mtlx_ctx.write(ng_doc)


class TestStandardSurfaceRootedIncludes:
    """Regression tests for issue #284: rooted #include paths.

    Generated GLSL overrides must emit library-rooted #include paths
    (e.g. ``libraries/pbrlib/genglsl/mx_conductor_bsdf.glsl``) so that
    MaterialX shader generation succeeds with default
    ``mx.getDefaultDataSearchPath()`` alone — without manually adding
    ``libraries/pbrlib/genglsl`` to the search path.
    """

    @pytest.mark.parametrize(
        "lobes",
        [
            pytest.param(standard_surface.LobeFlags(), id="full"),
            pytest.param(
                standard_surface.LobeFlags(coat=False, subsurface=False),
                id="coat0_subsurface0",
            ),
        ],
    )
    def test_default_search_path_glsl_codegen(self, aswf_lib_doc, lobes, tmp_path):
        """Generated overrides use rooted #includes and compile with default search paths."""
        import re
        import shutil
        import subprocess
        import MaterialX.PyMaterialXGenShader as mx_gen_shader
        import MaterialX.PyMaterialXGenGlsl as mx_gen_glsl
        from metashade.mtlx.generate import GlslGeneratorContext

        override_dir = tmp_path / "override"
        override_dir.mkdir()

        permutation = standard_surface.Permutation(aswf_lib_doc, lobes=lobes)
        with GlslGeneratorContext(
            base_name=permutation.func_name,
            out_dir=override_dir,
            impl_only=False,
        ) as glsl_ctx:
            permutation.generate_bsdf(glsl_ctx, aswf_lib_doc)
            glsl_path = glsl_ctx._src_path

        ng_doc = permutation.generate_surfaceshader_nodegraph()
        mx.writeToXmlFile(
            ng_doc, str(override_dir / permutation.surfaceshader_filename)
        )

        # 1. Verify every #include directive uses a library-rooted POSIX path.
        includes = re.findall(
            r'^#include\s+"([^"]+)"',
            glsl_path.read_text(encoding="utf-8"),
            flags=re.MULTILINE,
        )
        assert includes, "Expected #include directives in generated GLSL"
        for inc in includes:
            assert inc.startswith("libraries/pbrlib/genglsl/"), (
                f"Expected library-rooted include path, got: {inc!r}"
            )
            assert "\\" not in inc and ".." not in inc

        # 2. Load override + stdlib and generate GLSL using ONLY default
        #    mx.getDefaultDataSearchPath() (NO pbrlib/genglsl appended).
        default_sp = mx.getDefaultDataSearchPath()
        lib = mx.createDocument()
        mx.loadLibraries(
            [override_dir.name], mx.FileSearchPath(str(tmp_path)), lib
        )
        mx.loadLibraries(mx.getDefaultDataLibraryFolders(), default_sp, lib)

        category = (
            permutation._surfaceshader_category
            if permutation.name_suffix
            else "standard_surface"
        )
        material_xml = f"""<?xml version="1.0"?>
<materialx version="1.39">
  <{category} name="SR_test" type="surfaceshader" />
  <surfacematerial name="M_test" type="material">
    <input name="surfaceshader" type="surfaceshader" nodename="SR_test" />
  </surfacematerial>
</materialx>
"""
        mat_doc = mx.createDocument()
        mx.readFromXmlString(mat_doc, material_xml)
        mat_doc.setDataLibrary(lib)

        shadergen = mx_gen_glsl.GlslShaderGenerator.create()
        cms = mx_gen_shader.DefaultColorManagementSystem.create(
            shadergen.getTarget()
        )
        cms.loadLibrary(lib)
        shadergen.setColorManagementSystem(cms)

        context = mx_gen_shader.GenContext(shadergen)
        context.registerSourceCodeSearchPath(default_sp)

        # 3. Verify deduplication: rooted include resolves to the exact same
        #    normalized FilePath as the stock SourceCodeNode implementation.
        conductor_impl = next(
            i for i in lib.getImplementations()
            if i.getTarget() == "genglsl"
            and i.getNodeDefString().endswith("conductor_bsdf")
        )
        stock_resolved = context.resolveSourceFile(
            mx.FilePath(conductor_impl.getAttribute("file")),
            mx.FilePath(conductor_impl.getActiveSourceUri()).getParentPath(),
        )
        rooted_resolved = context.resolveSourceFile(
            mx.FilePath("libraries/pbrlib/genglsl/mx_conductor_bsdf.glsl"),
            mx.FilePath(str(override_dir)),
        )
        assert stock_resolved.asString() == rooted_resolved.asString()

        # 4. Generate pixel shader and compile with glslang if available.
        elem = mx_gen_shader.findRenderableElements(mat_doc)[0]
        shader = shadergen.generate("test_ss", elem, context)
        frag_src = shader.getSourceCode(mx_gen_shader.PIXEL_STAGE)
        assert permutation.func_name in frag_src

        glslang_exe = shutil.which("glslang") or shutil.which("glslangValidator")
        if glslang_exe:
            frag_path = tmp_path / "test_ss.frag"
            frag_path.write_text(frag_src, encoding="utf-8")
            result = subprocess.run(
                [glslang_exe, "-S", "frag", str(frag_path)],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0, (
                f"{glslang_exe} failed:\n{result.stdout}\n{result.stderr}"
            )
