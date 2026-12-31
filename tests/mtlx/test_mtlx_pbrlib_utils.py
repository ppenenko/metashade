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
Tests for single-source Metashade MaterialX ``pbrlib`` pure-math utility
overrides (``genglsl`` and ``genosl``).

Covers:
1. Reference baseline generation for ``genglsl`` and ``genosl``
   ``impl_only=True`` override libraries.
2. MaterialX ``GlslShaderGenerator`` codegen + ``glslangValidator`` compilation
   for every overridden ``ND_*`` nodedef (plus combined hair-BSDF graphs to
   verify zero symbol collisions with stock ``mx_chiang_hair_bsdf.glsl``).
3. MaterialX ``OslShaderGenerator`` codegen for every overridden ``ND_*``.
4. LLVMpipe GLSL pixel-diff render verification against stock MaterialX across
   the 2D parameter domain of every overridden node and multi-output port.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

mx = pytest.importorskip("MaterialX")

import MaterialX.PyMaterialXGenShader as mx_gen  # noqa: E402
import MaterialX.PyMaterialXGenGlsl as mx_glsl  # noqa: E402
import MaterialX.PyMaterialXGenOsl as mx_osl  # noqa: E402

from metashade.mtlx.generate import (  # noqa: E402
    GlslGeneratorContext,
    OslGeneratorContext,
)
from metashade.mtlx.pbrlib import utils as pbrlib_utils  # noqa: E402
from metashade.mtlx.util.testing import (  # noqa: E402
    GlslTestContext,
    OslTestContext,
)

_BASE_NAME = 'metashade_pbrlib_utils'
_SUBDIR = 'pbrlib_utils'


# ---------------------------------------------------------------------------
# Helpers for building UV-varying MaterialX test graphs
# ---------------------------------------------------------------------------

def _add_uv_channels(ng: mx.NodeGraph) -> tuple[str, str]:
    """Add ``texcoord`` and extract its ``u`` and ``v`` float channels."""
    ng.addNode('texcoord', 'tc', 'vector2')

    u_node = ng.addNode('extract', 'u', 'float')
    u_node.addInput('in', 'vector2').setNodeName('tc')
    u_node.setInputValue('index', 0, 'integer')

    v_node = ng.addNode('extract', 'v', 'float')
    v_node.addInput('in', 'vector2').setNodeName('tc')
    v_node.setInputValue('index', 1, 'integer')

    return 'u', 'v'


def _add_remap(
    ng: mx.NodeGraph,
    name: str,
    src_node: str,
    out_low: float,
    out_high: float,
) -> str:
    """Linearly remap a ``[0, 1]`` float node to ``[out_low, out_high]``."""
    mul = ng.addNode('multiply', f'{name}_mul', 'float')
    mul.addInput('in1', 'float').setNodeName(src_node)
    mul.setInputValue('in2', out_high - out_low, 'float')

    add = ng.addNode('add', name, 'float')
    add.addInput('in1', 'float').setNodeName(f'{name}_mul')
    add.setInputValue('in2', out_low, 'float')
    return name


def _wrap_vector2_as_color3(
    ng: mx.NodeGraph,
    src_node: str,
    src_output: str | None = None,
) -> mx.Output:
    """Convert a ``vector2`` node output into a ``color3`` graph output."""
    x_node = ng.addNode('extract', 'out_x', 'float')
    x_in = x_node.addInput('in', 'vector2')
    x_in.setNodeName(src_node)
    if src_output is not None:
        x_in.setOutputString(src_output)
    x_node.setInputValue('index', 0, 'integer')

    y_node = ng.addNode('extract', 'out_y', 'float')
    y_in = y_node.addInput('in', 'vector2')
    y_in.setNodeName(src_node)
    if src_output is not None:
        y_in.setOutputString(src_output)
    y_node.setInputValue('index', 1, 'integer')

    comb = ng.addNode('combine3', 'out_rgb', 'color3')
    comb.addInput('in1', 'float').setNodeName('out_x')
    comb.addInput('in2', 'float').setNodeName('out_y')
    comb.setInputValue('in3', 0.0, 'float')

    out = ng.addOutput('out', 'color3')
    out.setConnectedNode(comb)
    return out


def _wrap_vector3_as_color3(ng: mx.NodeGraph, src_node: str) -> mx.Output:
    """Convert a ``vector3`` node output into a ``color3`` graph output."""
    conv = ng.addNode('convert', 'out_rgb', 'color3')
    conv.addInput('in', 'vector3').setNodeName(src_node)
    out = ng.addOutput('out', 'color3')
    out.setConnectedNode(conv)
    return out


def _build_test_graph(doc: mx.Document, case_name: str) -> mx.Output:
    """Construct a UV-varying MaterialX graph exercising *case_name*."""
    ng = doc.addNodeGraph(f'NG_{case_name}')
    u, v = _add_uv_channels(ng)

    if case_name in ('artistic_ior_ior', 'artistic_ior_extinction'):
        # Sweep reflectivity and edge_color across [0, 1] in 3 channels.
        r_blue = _add_remap(ng, 'r_blue', u, 0.2, 0.95)
        refl = ng.addNode('combine3', 'refl', 'color3')
        refl.addInput('in1', 'float').setNodeName(u)
        refl.addInput('in2', 'float').setNodeName(v)
        refl.addInput('in3', 'float').setNodeName(r_blue)

        e_blue = _add_remap(ng, 'e_blue', v, 0.1, 0.9)
        edge = ng.addNode('combine3', 'edge', 'color3')
        edge.addInput('in1', 'float').setNodeName(v)
        edge.addInput('in2', 'float').setNodeName(u)
        edge.addInput('in3', 'float').setNodeName(e_blue)

        node = ng.addNode('artistic_ior', 'aior', 'multioutput')
        node.addInput('reflectivity', 'color3').setNodeName('refl')
        node.addInput('edge_color', 'color3').setNodeName('edge')

        port = 'ior' if case_name == 'artistic_ior_ior' else 'extinction'
        out = ng.addOutput('out', 'color3')
        out.setNodeName('aior')
        out.setOutputString(port)
        return out

    if case_name == 'blackbody':
        # Sweep 500K..28000K across U (covers clamps and all 3 spline regions).
        temp = _add_remap(ng, 'temp', u, 500.0, 28000.0)
        bb = ng.addNode('blackbody', 'bb', 'color3')
        bb.addInput('temperature', 'float').setNodeName(temp)
        out = ng.addOutput('out', 'color3')
        out.setConnectedNode(bb)
        return out

    if case_name == 'roughness_anisotropy':
        # Sweep roughness in [0, 1] and anisotropy in [-0.2, 1.0].
        aniso = _add_remap(ng, 'aniso', v, -0.2, 1.0)
        ra = ng.addNode('roughness_anisotropy', 'ra', 'vector2')
        ra.addInput('roughness', 'float').setNodeName(u)
        ra.addInput('anisotropy', 'float').setNodeName(aniso)
        return _wrap_vector2_as_color3(ng, 'ra')

    if case_name == 'roughness_dual':
        # Sweep roughness.x in [0, 1] and roughness.y in [-0.5, 1.0].
        ry = _add_remap(ng, 'ry', v, -0.5, 1.0)
        rvec = ng.addNode('combine2', 'rvec', 'vector2')
        rvec.addInput('in1', 'float').setNodeName(u)
        rvec.addInput('in2', 'float').setNodeName(ry)
        rd = ng.addNode('roughness_dual', 'rd', 'vector2')
        rd.addInput('roughness', 'vector2').setNodeName('rvec')
        return _wrap_vector2_as_color3(ng, 'rd')

    if case_name == 'deon_hair_absorption_from_melanin':
        mel = ng.addNode('deon_hair_absorption_from_melanin', 'mel', 'vector3')
        mel.addInput('melanin_concentration', 'float').setNodeName(u)
        mel.addInput('melanin_redness', 'float').setNodeName(v)
        return _wrap_vector3_as_color3(ng, 'mel')

    if case_name == 'chiang_hair_absorption_from_color':
        c_blue = _add_remap(ng, 'c_blue', u, 0.15, 0.9)
        c_node = ng.addNode('combine3', 'hair_col', 'color3')
        c_node.addInput('in1', 'float').setNodeName(u)
        c_node.addInput('in2', 'float').setNodeName(v)
        c_node.addInput('in3', 'float').setNodeName(c_blue)

        beta = _add_remap(ng, 'beta', v, 0.05, 1.0)
        abs_node = ng.addNode(
            'chiang_hair_absorption_from_color', 'habs', 'vector3'
        )
        abs_node.addInput('color', 'color3').setNodeName('hair_col')
        abs_node.addInput('azimuthal_roughness', 'float').setNodeName(beta)
        return _wrap_vector3_as_color3(ng, 'habs')

    if case_name in (
        'chiang_hair_roughness_R',
        'chiang_hair_roughness_TT',
        'chiang_hair_roughness_TRT',
    ):
        hr = ng.addNode('chiang_hair_roughness', 'hr', 'multioutput')
        hr.addInput('longitudinal', 'float').setNodeName(u)
        hr.addInput('azimuthal', 'float').setNodeName(v)
        hr.setInputValue('scale_TT', 0.5, 'float')
        hr.setInputValue('scale_TRT', 2.0, 'float')
        suffix = case_name.rsplit('_', 1)[1]
        return _wrap_vector2_as_color3(ng, 'hr', f'roughness_{suffix}')

    raise ValueError(f'Unknown test case: {case_name}')


_CASE_TO_OVERRIDE = {
    'artistic_ior_ior': 'ND_artistic_ior',
    'artistic_ior_extinction': 'ND_artistic_ior',
    'blackbody': 'ND_blackbody',
    'roughness_anisotropy': 'ND_roughness_anisotropy',
    'roughness_dual': 'ND_roughness_dual',
    'deon_hair_absorption_from_melanin': (
        'ND_deon_hair_absorption_from_melanin'
    ),
    'chiang_hair_absorption_from_color': (
        'ND_chiang_hair_absorption_from_color'
    ),
    'chiang_hair_roughness_R': 'ND_chiang_hair_roughness',
    'chiang_hair_roughness_TT': 'ND_chiang_hair_roughness',
    'chiang_hair_roughness_TRT': 'ND_chiang_hair_roughness',
}

_OVERRIDE_BY_NODEDEF = {o.nodedef_name: o for o in pbrlib_utils.OVERRIDES}


def _load_doc_with_optional_overrides(
    override_dir: Path | None,
    target: str,
) -> tuple[mx.Document, mx.FileSearchPath]:
    """Load stock MaterialX libraries, optionally overridden by Metashade."""
    doc = mx.createDocument()
    stock_sp = mx.getDefaultDataSearchPath()
    search_path = mx.FileSearchPath()

    if override_dir is not None:
        impl_mtlx = override_dir / f'{_BASE_NAME}_{target}_impl.mtlx'
        mx.readFromXmlFile(doc, str(impl_mtlx))
        search_path.append(mx.FilePath(str(override_dir)))

    mx.loadLibraries(mx.getDefaultDataLibraryFolders(), stock_sp, doc)
    search_path.append(stock_sp)
    return doc, search_path


@pytest.fixture(scope='module')
def override_lib_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate both ``genglsl`` and ``genosl`` override libraries."""
    out_dir = tmp_path_factory.mktemp('pbrlib_utils_overrides')
    with GlslGeneratorContext(_BASE_NAME, out_dir, impl_only=True) as gctx:
        glsl_nds = pbrlib_utils.generate(gctx)
    with OslGeneratorContext(_BASE_NAME, out_dir, impl_only=True) as octx:
        osl_nds = pbrlib_utils.generate(octx)
    assert glsl_nds == osl_nds
    return out_dir


# ---------------------------------------------------------------------------
# 1. Baseline ref generation (GLSL + OSL, impl_only=True)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    'ctx_cls',
    [GlslTestContext, OslTestContext],
    ids=['glsl', 'osl'],
)
def test_generate_pbrlib_utils_overrides(ctx_cls):
    """Generate GLSL & OSL impl_only override libraries and RefDiff them."""
    with ctx_cls(
        base_name=_BASE_NAME, impl_only=True, subdir=_SUBDIR
    ) as ctx:
        overridden = pbrlib_utils.generate(ctx)
    assert len(overridden) == 7
    assert set(overridden) == {o.nodedef_name for o in pbrlib_utils.OVERRIDES}


# ---------------------------------------------------------------------------
# 2. MaterialX GlslShaderGenerator + glslangValidator verification
# ---------------------------------------------------------------------------

@pytest.mark.parametrize('case_name', list(_CASE_TO_OVERRIDE.keys()))
def test_glsl_codegen_and_compile(override_lib_dir, tmp_path, case_name):
    """Verify every overridden ND_* wins in GlslShaderGenerator & compiles."""
    nodedef_name = _CASE_TO_OVERRIDE[case_name]
    override = _OVERRIDE_BY_NODEDEF[nodedef_name]

    doc, sp = _load_doc_with_optional_overrides(override_lib_dir, 'genglsl')
    resolved = doc.getNodeDef(nodedef_name).getImplementation('genglsl')
    assert resolved is not None
    assert resolved.getFunction() == override.func_name

    out = _build_test_graph(doc, case_name)
    gen = mx_glsl.GlslShaderGenerator.create()
    ctx = mx_gen.GenContext(gen)
    ctx.registerSourceCodeSearchPath(sp)
    shader = gen.generate(f'test_{case_name}', out, ctx)

    frag_src = shader.getSourceCode(mx_gen.PIXEL_STAGE)
    assert f'{override.func_name}(' in frag_src

    glslang = shutil.which('glslangValidator')
    if glslang is not None:
        frag_path = tmp_path / f'{case_name}.frag'
        frag_path.write_text(frag_src)
        result = subprocess.run(
            [glslang, '-S', 'frag', str(frag_path)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, (
            f'glslangValidator failed for {case_name}:\n'
            f'{result.stdout}\n{result.stderr}'
        )


def test_glsl_combined_chiang_hair_bsdf_no_symbol_clash(
    override_lib_dir, tmp_path
):
    """Verify Metashade hair utilities coexist with stock chiang_hair_bsdf."""
    doc, sp = _load_doc_with_optional_overrides(override_lib_dir, 'genglsl')

    hr = doc.addNode('chiang_hair_roughness', 'hr', 'multioutput')
    hr.setInputValue('longitudinal', 0.25, 'float')
    hr.setInputValue('azimuthal', 0.35, 'float')

    mel = doc.addNode('deon_hair_absorption_from_melanin', 'mel', 'vector3')
    mel.setInputValue('melanin_concentration', 0.4, 'float')
    mel.setInputValue('melanin_redness', 0.6, 'float')

    bsdf = doc.addNode('chiang_hair_bsdf', 'hair_bsdf', 'BSDF')
    for lobe in ('R', 'TT', 'TRT'):
        inp = bsdf.addInput(f'roughness_{lobe}', 'vector2')
        inp.setNodeName('hr')
        inp.setOutputString(f'roughness_{lobe}')
    bsdf.addInput('absorption_coefficient', 'vector3').setNodeName('mel')

    surf = doc.addNode('surface', 'hair_surf', 'surfaceshader')
    surf.addInput('bsdf', 'BSDF').setNodeName('hair_bsdf')

    gen = mx_glsl.GlslShaderGenerator.create()
    ctx = mx_gen.GenContext(gen)
    ctx.registerSourceCodeSearchPath(sp)
    shader = gen.generate('test_hair_combined', surf, ctx)

    frag_src = shader.getSourceCode(mx_gen.PIXEL_STAGE)
    assert 'mx_metashade_chiang_hair_roughness(' in frag_src
    assert 'mx_metashade_deon_hair_absorption_from_melanin(' in frag_src
    assert 'mx_chiang_hair_bsdf(' in frag_src

    glslang = shutil.which('glslangValidator')
    if glslang is not None:
        frag_path = tmp_path / 'hair_combined.frag'
        frag_path.write_text(frag_src)
        result = subprocess.run(
            [glslang, '-S', 'frag', str(frag_path)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, (
            f'glslangValidator failed for combined hair shader:\n'
            f'{result.stdout}\n{result.stderr}'
        )


# ---------------------------------------------------------------------------
# 3. MaterialX OslShaderGenerator verification
# ---------------------------------------------------------------------------

@pytest.mark.parametrize('case_name', list(_CASE_TO_OVERRIDE.keys()))
def test_osl_codegen(override_lib_dir, case_name):
    """Verify every overridden ND_* generates cleanly in OslShaderGenerator."""
    nodedef_name = _CASE_TO_OVERRIDE[case_name]
    override = _OVERRIDE_BY_NODEDEF[nodedef_name]

    doc, sp = _load_doc_with_optional_overrides(override_lib_dir, 'genosl')
    resolved = doc.getNodeDef(nodedef_name).getImplementation('genosl')
    assert resolved is not None
    assert resolved.getFunction() == override.func_name

    out = _build_test_graph(doc, case_name)
    gen = mx_osl.OslShaderGenerator.create()
    ctx = mx_gen.GenContext(gen)
    ctx.registerSourceCodeSearchPath(sp)
    shader = gen.generate(f'test_{case_name}', out, ctx)

    osl_src = shader.getSourceCode(mx_gen.PIXEL_STAGE)
    assert f'{override.func_name}(' in osl_src
    assert f'void {override.func_name}(' in osl_src


# ---------------------------------------------------------------------------
# 4. LLVMpipe GLSL pixel-diff render verification vs stock MaterialX
# ---------------------------------------------------------------------------

def _wrap_as_emissive_surface(
    ng: mx.NodeGraph, color_out: mx.Output
) -> mx.Output:
    """Wrap a ``color3`` graph output into an emissive ``surfaceshader``.

    Stock MaterialX places the three hair utility functions inside
    ``mx_chiang_hair_bsdf.glsl``, which references ``mx_environment_radiance``
    and therefore requires a BSDF-bearing surface shader context to compile.
    Wiring the utility output into ``uniform_edf`` alongside a zero-weight
    BSDF preserves the exact utility RGB values while satisfying stock's
    header dependencies.
    """
    color_node_name = color_out.getNodeName()
    color_output_str = color_out.getOutputString()
    ng.removeOutput(color_out.getName())

    edf = ng.addNode('uniform_edf', 'emissive_edf', 'EDF')
    edf_in = edf.addInput('color', 'color3')
    edf_in.setNodeName(color_node_name)
    if color_output_str:
        edf_in.setOutputString(color_output_str)

    bsdf = ng.addNode('oren_nayar_diffuse_bsdf', 'zero_bsdf', 'BSDF')
    bsdf.setInputValue('weight', 0.0, 'float')

    surf = ng.addNode('surface', 'emissive_surf', 'surfaceshader')
    surf.addInput('bsdf', 'BSDF').setNodeName('zero_bsdf')
    surf.addInput('edf', 'EDF').setNodeName('emissive_edf')

    out = ng.addOutput('out', 'surfaceshader')
    out.setConnectedNode(surf)
    return out


_HAIR_RENDER_CASES = frozenset({
    'deon_hair_absorption_from_melanin',
    'chiang_hair_absorption_from_color',
    'chiang_hair_roughness_R',
    'chiang_hair_roughness_TT',
    'chiang_hair_roughness_TRT',
})


def _render_texture_space(
    renderer,
    shader: mx_gen.Shader,
    width: int = 64,
    height: int = 64,
) -> list[tuple[float, float, float]]:
    """Render *shader* in UV texture space via PyMaterialXRenderGlsl."""
    renderer.createProgram(shader)
    renderer.validateInputs()
    renderer.renderTextureSpace(mx.Vector2(0.0, 0.0), mx.Vector2(1.0, 1.0))
    image = renderer.captureImage(None)

    pixels: list[tuple[float, float, float]] = []
    for y in range(height):
        for x in range(width):
            c = image.getTexelColor(x, y)
            pixels.append((c[0], c[1], c[2]))
    return pixels


@pytest.fixture(scope='module')
def glsl_renderer():
    """Initialize a 64x64 FLOAT32 GlslRenderer, skipping if GL is absent."""
    if not os.environ.get('DISPLAY'):
        pytest.skip('DISPLAY is not set (run under xvfb-run for GLSL render)')

    try:
        import MaterialX.PyMaterialXRender as mx_render
        import MaterialX.PyMaterialXRenderGlsl as mx_render_glsl
    except ImportError:
        pytest.skip('PyMaterialXRenderGlsl is not available')

    renderer = mx_render_glsl.GlslRenderer.create(
        64, 64, mx_render.BaseType.FLOAT
    )
    try:
        renderer.initialize()
    except Exception as exc:
        pytest.skip(f'OpenGL context initialization unavailable: {exc}')

    image_handler = mx_render_glsl.GLTextureHandler.create(
        mx_render.StbImageLoader.create()
    )
    renderer.setImageHandler(image_handler)
    return renderer


@pytest.mark.parametrize('case_name', list(_CASE_TO_OVERRIDE.keys()))
def test_glsl_render_pixel_diff_vs_stock(
    override_lib_dir, glsl_renderer, case_name
):
    """Render UV-varying graphs in LLVMpipe and diff Metashade vs stock."""
    nodedef_name = _CASE_TO_OVERRIDE[case_name]
    override = _OVERRIDE_BY_NODEDEF[nodedef_name]
    needs_surface = case_name in _HAIR_RENDER_CASES

    # Stock MaterialX shader
    stock_doc, stock_sp = _load_doc_with_optional_overrides(None, 'genglsl')
    stock_out = _build_test_graph(stock_doc, case_name)
    if needs_surface:
        stock_out = _wrap_as_emissive_surface(stock_out.getParent(), stock_out)
    stock_gen = mx_glsl.GlslShaderGenerator.create()
    stock_ctx = mx_gen.GenContext(stock_gen)
    stock_ctx.registerSourceCodeSearchPath(stock_sp)
    stock_shader = stock_gen.generate(
        f'stock_{case_name}', stock_out, stock_ctx
    )

    # Metashade-overridden shader
    ms_doc, ms_sp = _load_doc_with_optional_overrides(
        override_lib_dir, 'genglsl'
    )
    ms_out = _build_test_graph(ms_doc, case_name)
    if needs_surface:
        ms_out = _wrap_as_emissive_surface(ms_out.getParent(), ms_out)
    ms_gen = mx_glsl.GlslShaderGenerator.create()
    ms_ctx = mx_gen.GenContext(ms_gen)
    ms_ctx.registerSourceCodeSearchPath(ms_sp)
    ms_shader = ms_gen.generate(f'ms_{case_name}', ms_out, ms_ctx)
    assert f'{override.func_name}(' in ms_shader.getSourceCode(
        mx_gen.PIXEL_STAGE
    )

    stock_pixels = _render_texture_space(glsl_renderer, stock_shader)
    ms_pixels = _render_texture_space(glsl_renderer, ms_shader)

    assert len(stock_pixels) == len(ms_pixels)
    max_val = max(abs(p[ch]) for p in ms_pixels for ch in range(3))
    assert max_val > 0.0, f'{case_name}: rendered image is all zeros'

    diffs = [
        abs(a[ch] - b[ch])
        for a, b in zip(stock_pixels, ms_pixels)
        for ch in range(3)
    ]
    max_diff = max(diffs)
    mean_diff = sum(diffs) / len(diffs)
    print(
        f'[{case_name}] max_abs_diff={max_diff:.3e}, '
        f'mean_abs_diff={mean_diff:.3e}'
    )
    assert max_diff < 1e-5, (
        f'{case_name}: pixel diff vs stock too large '
        f'(max={max_diff:.3e}, mean={mean_diff:.3e})'
    )
