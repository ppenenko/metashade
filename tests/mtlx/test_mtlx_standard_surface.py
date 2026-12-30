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

import shutil
import subprocess

import pytest

mx = pytest.importorskip("MaterialX")

from metashade.mtlx.generate import GlslGeneratorContext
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


def _extract_glsl_function(source: str, signature_prefix: str) -> str:
    idx = source.find(signature_prefix)
    assert idx != -1, f"Could not find {signature_prefix!r} in generated GLSL"
    start = source.rfind("\n", 0, idx) + 1
    end = source.find("\n}\n", idx)
    assert end != -1, f"Could not find closing brace for {signature_prefix!r}"
    return source[start:end + 3]


def _extract_emission_lines(func_body: str, surface_var: str) -> list[str]:
    keywords = (
        "emission",
        "coat_ior",
        "schlick_edf",
        "mix_edf",
        "uniform_edf",
        "blended_coat",
        "multiply_edf",
    )
    return [
        line.replace(surface_var, "surface_out")
        for line in func_body.splitlines()[1:]
        if any(k in line for k in keywords)
    ]


def _generate_glsl_for_material(
    aswf_lib_doc,
    material_xml: str,
    tmp_path,
    *,
    perm=None,
    override_stock: bool = False,
) -> tuple[str, str]:
    mx_gen_shader = pytest.importorskip("MaterialX.PyMaterialXGenShader")
    mx_gen_glsl = pytest.importorskip("MaterialX.PyMaterialXGenGlsl")

    lib_dir = None
    if perm is not None:
        lib_dir = tmp_path / (perm.name_suffix.lstrip("_") or "full")
        lib_dir.mkdir(exist_ok=True)
        with GlslGeneratorContext(
            base_name=perm.func_name,
            out_dir=lib_dir,
            impl_only=False,
        ) as glsl_ctx:
            perm.generate_bsdf(glsl_ctx, aswf_lib_doc)
        ng_doc = perm.generate_surfaceshader_nodegraph()
        mx.writeToXmlFile(
            ng_doc, str(lib_dir / perm.surfaceshader_filename),
        )

    sp = mx.getDefaultDataSearchPath()
    if lib_dir is not None:
        sp.append(mx.FilePath(str(lib_dir)))

    doc = mx.createDocument()
    mx.loadLibraries(mx.getDefaultDataLibraryFolders(), sp, doc)
    if override_stock:
        for impl in list(doc.getImplementations()):
            if impl.getNodeDefString() == _SURFACESHADER_NODEDEF:
                doc.removeImplementation(impl.getName())
    if lib_dir is not None:
        for mtlx_file in sorted(lib_dir.glob("*.mtlx")):
            mx.readFromXmlFile(doc, str(mtlx_file))

    mx.readFromXmlString(doc, material_xml)
    ok, msg = doc.validate()
    assert ok, f"Document validation failed: {msg}"

    gen = mx_gen_glsl.GlslShaderGenerator.create()
    ctx = mx_gen_shader.GenContext(gen)
    ctx.registerSourceCodeSearchPath(sp)
    for rel in ("libraries/pbrlib/genglsl", "libraries/stdlib/genglsl"):
        found = sp.find(mx.FilePath(rel))
        if found.exists():
            ctx.registerSourceCodeSearchPath(found)

    renderables = mx_gen_shader.findRenderableElements(doc)
    assert renderables, "No renderable element found"
    shader = gen.generate("TestShader", renderables[0], ctx)
    return (
        shader.getSourceCode(mx_gen_shader.VERTEX_STAGE),
        shader.getSourceCode(mx_gen_shader.PIXEL_STAGE),
    )


def _validate_glsl_with_glslang(tmp_path, name: str, vs: str, ps: str):
    validator = shutil.which("glslangValidator") or shutil.which("glslang")
    if validator is None:
        return
    for ext, src in (("vert", vs), ("frag", ps)):
        shader_path = tmp_path / f"{name}.{ext}"
        shader_path.write_text(src)
        res = subprocess.run(
            [validator, str(shader_path)],
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0, (
            f"{validator} failed for {shader_path.name}:\n"
            f"{res.stdout}\n{res.stderr}"
        )


class TestStandardSurfaceCoatEmission:
    """Regression tests for coat-attenuated emission (issue #228)."""

    @pytest.mark.parametrize(
        "lobes",
        [
            pytest.param(standard_surface.LobeFlags(), id="full"),
            pytest.param(
                standard_surface.LobeFlags(sheen=False, subsurface=False),
                id="sheen0_subsurface0",
            ),
        ],
    )
    def test_coat_attenuated_emission_nodegraph(self, aswf_lib_doc, lobes):
        """When coat is active, emission is tinted and Fresnel-attenuated."""
        perm = standard_surface.Permutation(aswf_lib_doc, lobes=lobes)
        ng_doc = perm.generate_surfaceshader_nodegraph()

        doc = mx.createDocument()
        doc.importLibrary(aswf_lib_doc)
        doc.copyContentFrom(ng_doc)
        ok, msg = doc.validate()
        assert ok, f"Validation failed: {msg}"

        ng = ng_doc.getNodeGraph(perm.nodegraph_name)
        surface = ng.getNode("surface_ctor")
        assert surface.getInput("edf").getNodeName() == (
            "blended_coat_emission_edf"
        )

        tint = ng.getNode("coat_tinted_emission_edf")
        assert tint is not None
        assert tint.getCategory() == "multiply"
        assert tint.getInput("in1").getNodeName() == "emission_edf"
        assert tint.getInput("in2").getInterfaceName() == "coat_color"

        schlick = ng.getNode("coat_emission_edf")
        assert schlick is not None
        assert schlick.getCategory() == "generalized_schlick_edf"
        assert schlick.getInput("color0").getNodeName() == "emission_color0"
        assert schlick.getInput("color90").getValueString() == "0.0, 0.0, 0.0"
        assert schlick.getInput("exponent").getValueString() == "5.0"
        assert schlick.getInput("base").getNodeName() == (
            "coat_tinted_emission_edf"
        )

        blended = ng.getNode("blended_coat_emission_edf")
        assert blended is not None
        assert blended.getCategory() == "mix"
        assert blended.getInput("fg").getNodeName() == "coat_emission_edf"
        assert blended.getInput("bg").getNodeName() == "emission_edf"
        assert blended.getInput("mix").getInterfaceName() == "coat"

        assert ng.getNode("one_minus_coat_ior").getInput(
            "in2"
        ).getInterfaceName() == "coat_IOR"
        assert ng.getNode("one_plus_coat_ior").getInput(
            "in2"
        ).getInterfaceName() == "coat_IOR"

    def test_pruned_coat_emission_nodegraph(self, aswf_lib_doc):
        """When coat is pruned, emission wires uniform_edf directly."""
        perm = standard_surface.Permutation(
            aswf_lib_doc, lobes=standard_surface.LobeFlags(coat=False),
        )
        ng_doc = perm.generate_surfaceshader_nodegraph()

        doc = mx.createDocument()
        doc.importLibrary(aswf_lib_doc)
        doc.copyContentFrom(ng_doc)
        ok, msg = doc.validate()
        assert ok, f"Validation failed: {msg}"

        ng = ng_doc.getNodeGraph(perm.nodegraph_name)
        surface = ng.getNode("surface_ctor")
        assert surface.getInput("edf").getNodeName() == "emission_edf"

        for coat_node in (
            "one_minus_coat_ior",
            "one_plus_coat_ior",
            "coat_ior_to_F0_sqrt",
            "coat_ior_to_F0",
            "one_minus_coat_ior_to_F0",
            "coat_tinted_emission_edf",
            "emission_color0",
            "coat_emission_edf",
            "blended_coat_emission_edf",
        ):
            assert ng.getNode(coat_node) is None

    def test_coat_emission_glsl_matches_stock(self, aswf_lib_doc, tmp_path):
        """Generated GLSL for coated emission matches stock standard_surface."""
        coat_emission_mat = """<?xml version="1.0"?>
<materialx version="1.39">
  <standard_surface name="SR_coated_emissive" type="surfaceshader">
    <input name="base" type="float" value="0.8" />
    <input name="base_color" type="color3" value="0.2, 0.3, 0.4" />
    <input name="coat" type="float" value="0.75" />
    <input name="coat_color" type="color3" value="0.9, 0.5, 0.2" />
    <input name="coat_IOR" type="float" value="1.7" />
    <input name="emission" type="float" value="2.0" />
    <input name="emission_color" type="color3" value="0.4, 0.8, 1.0" />
  </standard_surface>
  <surfacematerial name="M_coated_emissive" type="material">
    <input name="surfaceshader" type="surfaceshader" nodename="SR_coated_emissive" />
  </surfacematerial>
</materialx>
"""
        full_perm = standard_surface.Permutation(aswf_lib_doc)
        vs_stock, ps_stock = _generate_glsl_for_material(
            aswf_lib_doc, coat_emission_mat, tmp_path,
        )
        vs_ms, ps_ms = _generate_glsl_for_material(
            aswf_lib_doc, coat_emission_mat, tmp_path,
            perm=full_perm, override_stock=True,
        )

        assert "mx_metashade_standard_surface_bsdf" in ps_ms
        stock_fn = _extract_glsl_function(
            ps_stock, "void NG_standard_surface_surfaceshader_100(",
        )
        ms_fn = _extract_glsl_function(
            ps_ms, "void NG_metashade_standard_surface(",
        )
        assert "mx_multiply_edf_color3" in ms_fn
        assert "mx_generalized_schlick_edf" in ms_fn
        assert "mx_mix_edf" in ms_fn
        assert _extract_emission_lines(ms_fn, "surface_ctor_out") == (
            _extract_emission_lines(stock_fn, "shader_constructor_out")
        )

        coat0_perm = standard_surface.Permutation(
            aswf_lib_doc, lobes=standard_surface.LobeFlags(coat=False),
        )
        coat0_mat = f"""<?xml version="1.0"?>
<materialx version="1.39">
  <{coat0_perm._surfaceshader_category} name="SR_emissive_coat0" type="surfaceshader">
    <input name="base" type="float" value="0.8" />
    <input name="emission" type="float" value="2.0" />
    <input name="emission_color" type="color3" value="0.4, 0.8, 1.0" />
  </{coat0_perm._surfaceshader_category}>
  <surfacematerial name="M_emissive_coat0" type="material">
    <input name="surfaceshader" type="surfaceshader" nodename="SR_emissive_coat0" />
  </surfacematerial>
</materialx>
"""
        vs_coat0, ps_coat0 = _generate_glsl_for_material(
            aswf_lib_doc, coat0_mat, tmp_path, perm=coat0_perm,
        )
        coat0_fn = _extract_glsl_function(
            ps_coat0, "void NG_metashade_standard_surface_coat0(",
        )
        assert "mx_uniform_edf" in coat0_fn
        assert "mx_generalized_schlick_edf" not in coat0_fn
        assert "mx_multiply_edf_color3" not in coat0_fn
        assert "mx_mix_edf" not in coat0_fn

        _validate_glsl_with_glslang(tmp_path, "full_coat_em", vs_ms, ps_ms)
        _validate_glsl_with_glslang(tmp_path, "coat0_em", vs_coat0, ps_coat0)
