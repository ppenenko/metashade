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
Tests for single-source Metashade overrides of MaterialX ``stdlib`` Math &
Geometry nodes (``rotate2d``, ``rotate3d``, ``normalmap``,
``transformmatrix``, and ``creatematrix``) on both ``genglsl`` and ``genosl``.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import pytest

mx = pytest.importorskip('MaterialX')
mxglsl = pytest.importorskip('MaterialX.PyMaterialXGenGlsl')
mxosl = pytest.importorskip('MaterialX.PyMaterialXGenOsl')
mxshader = pytest.importorskip('MaterialX.PyMaterialXGenShader')

from metashade.mtlx.generate import GlslGeneratorContext, OslGeneratorContext
from metashade.mtlx.stdlib import math as stdlib_math
from metashade.mtlx.util.testing import GlslTestContext, OslTestContext


_BASE_NAME = 'metashade_stdlib_math'
_SUBDIR = 'stdlib_math'


# Representative MaterialX nodegraphs for each overridden nodedef.
# Every graph depends on texcoord so shader compilers cannot constant-fold the
# overridden function away, and outputs a color3 in [0, 1]-friendly range.
_NODEDEF_GRAPHS: dict[str, str] = {
    'ND_rotate2d_vector2': """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="NG_test">
    <texcoord name="uv" type="vector2" />
    <rotate2d name="rot2" type="vector2">
      <input name="in" type="vector2" nodename="uv" />
      <input name="amount" type="float" value="37.0" />
    </rotate2d>
    <separate2 name="sep" type="multioutput">
      <input name="in" type="vector2" nodename="rot2" />
    </separate2>
    <combine3 name="out_col" type="color3">
      <input name="in1" type="float" nodename="sep" output="outx" />
      <input name="in2" type="float" nodename="sep" output="outy" />
      <input name="in3" type="float" value="0.25" />
    </combine3>
    <output name="out" type="color3" nodename="out_col" />
  </nodegraph>
</materialx>""",

    'ND_rotate3d_vector3': """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="NG_test">
    <texcoord name="uv" type="vector2" />
    <separate2 name="sep" type="multioutput">
      <input name="in" type="vector2" nodename="uv" />
    </separate2>
    <combine3 name="v3" type="vector3">
      <input name="in1" type="float" nodename="sep" output="outx" />
      <input name="in2" type="float" nodename="sep" output="outy" />
      <input name="in3" type="float" value="0.4" />
    </combine3>
    <rotate3d name="rot3" type="vector3">
      <input name="in" type="vector3" nodename="v3" />
      <input name="amount" type="float" value="63.0" />
      <input name="axis" type="vector3" value="1.0, 2.0, 3.0" />
    </rotate3d>
    <convert name="out_col" type="color3">
      <input name="in" type="vector3" nodename="rot3" />
    </convert>
    <output name="out" type="color3" nodename="out_col" />
  </nodegraph>
</materialx>""",

    'ND_normalmap_vector2': """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="NG_test">
    <texcoord name="uv" type="vector2" />
    <separate2 name="sep" type="multioutput">
      <input name="in" type="vector2" nodename="uv" />
    </separate2>
    <combine3 name="sample_nz" type="vector3">
      <input name="in1" type="float" nodename="sep" output="outx" />
      <input name="in2" type="float" nodename="sep" output="outy" />
      <input name="in3" type="float" value="0.85" />
    </combine3>
    <ifgreater name="sample" type="vector3">
      <input name="value1" type="float" nodename="sep" output="outx" />
      <input name="value2" type="float" value="0.2" />
      <input name="in1" type="vector3" nodename="sample_nz" />
      <input name="in2" type="vector3" value="0.0, 0.0, 0.0" />
    </ifgreater>
    <constant name="n_vec" type="vector3">
      <input name="value" type="vector3" value="0.0, 0.0, 1.0" />
    </constant>
    <constant name="t_vec" type="vector3">
      <input name="value" type="vector3" value="1.0, 0.0, 0.0" />
    </constant>
    <constant name="b_vec" type="vector3">
      <input name="value" type="vector3" value="0.0, 1.0, 0.0" />
    </constant>
    <normalmap name="nm" type="vector3">
      <input name="in" type="vector3" nodename="sample" />
      <input name="scale" type="vector2" value="1.5, 0.7" />
      <input name="normal" type="vector3" nodename="n_vec" />
      <input name="tangent" type="vector3" nodename="t_vec" />
      <input name="bitangent" type="vector3" nodename="b_vec" />
    </normalmap>
    <convert name="out_col" type="color3">
      <input name="in" type="vector3" nodename="nm" />
    </convert>
    <output name="out" type="color3" nodename="out_col" />
  </nodegraph>
</materialx>""",

    'ND_normalmap_float': """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="NG_test">
    <texcoord name="uv" type="vector2" />
    <separate2 name="sep" type="multioutput">
      <input name="in" type="vector2" nodename="uv" />
    </separate2>
    <combine3 name="sample" type="vector3">
      <input name="in1" type="float" nodename="sep" output="outx" />
      <input name="in2" type="float" nodename="sep" output="outy" />
      <input name="in3" type="float" value="0.9" />
    </combine3>
    <constant name="n_vec" type="vector3">
      <input name="value" type="vector3" value="0.0, 0.6, 0.8" />
    </constant>
    <constant name="t_vec" type="vector3">
      <input name="value" type="vector3" value="1.0, 0.0, 0.0" />
    </constant>
    <constant name="b_vec" type="vector3">
      <input name="value" type="vector3" value="0.0, 0.8, -0.6" />
    </constant>
    <normalmap name="nm" type="vector3">
      <input name="in" type="vector3" nodename="sample" />
      <input name="scale" type="float" value="1.3" />
      <input name="normal" type="vector3" nodename="n_vec" />
      <input name="tangent" type="vector3" nodename="t_vec" />
      <input name="bitangent" type="vector3" nodename="b_vec" />
    </normalmap>
    <convert name="out_col" type="color3">
      <input name="in" type="vector3" nodename="nm" />
    </convert>
    <output name="out" type="color3" nodename="out_col" />
  </nodegraph>
</materialx>""",

    'ND_transformmatrix_vector2M3': """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="NG_test">
    <texcoord name="uv" type="vector2" />
    <transformmatrix name="tm" type="vector2">
      <input name="in" type="vector2" nodename="uv" />
      <input name="mat" type="matrix33" value="0.8, 0.2, 0.0,  -0.3, 0.9, 0.0,  0.15, 0.05, 1.0" />
    </transformmatrix>
    <separate2 name="sep" type="multioutput">
      <input name="in" type="vector2" nodename="tm" />
    </separate2>
    <combine3 name="out_col" type="color3">
      <input name="in1" type="float" nodename="sep" output="outx" />
      <input name="in2" type="float" nodename="sep" output="outy" />
      <input name="in3" type="float" value="0.5" />
    </combine3>
    <output name="out" type="color3" nodename="out_col" />
  </nodegraph>
</materialx>""",

    'ND_transformmatrix_vector3M4': """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="NG_test">
    <texcoord name="uv" type="vector2" />
    <separate2 name="sep" type="multioutput">
      <input name="in" type="vector2" nodename="uv" />
    </separate2>
    <combine3 name="v3" type="vector3">
      <input name="in1" type="float" nodename="sep" output="outx" />
      <input name="in2" type="float" nodename="sep" output="outy" />
      <input name="in3" type="float" value="0.3" />
    </combine3>
    <transformmatrix name="tm" type="vector3">
      <input name="in" type="vector3" nodename="v3" />
      <input name="mat" type="matrix44" value="0.7, 0.1, 0.05, 0.0,  -0.2, 0.8, 0.1, 0.0,  0.05, -0.1, 0.9, 0.0,  0.1, 0.15, 0.2, 1.0" />
    </transformmatrix>
    <convert name="out_col" type="color3">
      <input name="in" type="vector3" nodename="tm" />
    </convert>
    <output name="out" type="color3" nodename="out_col" />
  </nodegraph>
</materialx>""",

    'ND_creatematrix_vector3_matrix33': """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="NG_test">
    <texcoord name="uv" type="vector2" />
    <creatematrix name="cm" type="matrix33">
      <input name="in1" type="vector3" value="0.75, 0.25, 0.0" />
      <input name="in2" type="vector3" value="-0.15, 0.85, 0.0" />
      <input name="in3" type="vector3" value="0.1, 0.2, 1.0" />
    </creatematrix>
    <transformmatrix name="tm" type="vector2">
      <input name="in" type="vector2" nodename="uv" />
      <input name="mat" type="matrix33" nodename="cm" />
    </transformmatrix>
    <separate2 name="sep" type="multioutput">
      <input name="in" type="vector2" nodename="tm" />
    </separate2>
    <combine3 name="out_col" type="color3">
      <input name="in1" type="float" nodename="sep" output="outx" />
      <input name="in2" type="float" nodename="sep" output="outy" />
      <input name="in3" type="float" value="0.3" />
    </combine3>
    <output name="out" type="color3" nodename="out_col" />
  </nodegraph>
</materialx>""",

    'ND_creatematrix_vector3_matrix44': """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="NG_test">
    <texcoord name="uv" type="vector2" />
    <separate2 name="sep" type="multioutput">
      <input name="in" type="vector2" nodename="uv" />
    </separate2>
    <combine3 name="v3" type="vector3">
      <input name="in1" type="float" nodename="sep" output="outx" />
      <input name="in2" type="float" nodename="sep" output="outy" />
      <input name="in3" type="float" value="0.5" />
    </combine3>
    <creatematrix name="cm" type="matrix44">
      <input name="in1" type="vector3" value="0.8, 0.1, 0.0" />
      <input name="in2" type="vector3" value="-0.1, 0.7, 0.2" />
      <input name="in3" type="vector3" value="0.0, -0.2, 0.9" />
      <input name="in4" type="vector3" value="0.1, 0.2, 0.05" />
    </creatematrix>
    <transformmatrix name="tm" type="vector3">
      <input name="in" type="vector3" nodename="v3" />
      <input name="mat" type="matrix44" nodename="cm" />
    </transformmatrix>
    <convert name="out_col" type="color3">
      <input name="in" type="vector3" nodename="tm" />
    </convert>
    <output name="out" type="color3" nodename="out_col" />
  </nodegraph>
</materialx>""",

    'ND_creatematrix_vector4_matrix44': """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="NG_test">
    <texcoord name="uv" type="vector2" />
    <separate2 name="sep" type="multioutput">
      <input name="in" type="vector2" nodename="uv" />
    </separate2>
    <combine3 name="v3" type="vector3">
      <input name="in1" type="float" nodename="sep" output="outx" />
      <input name="in2" type="float" nodename="sep" output="outy" />
      <input name="in3" type="float" value="0.4" />
    </combine3>
    <creatematrix name="cm" type="matrix44">
      <input name="in1" type="vector4" value="0.6, 0.2, 0.1, 0.0" />
      <input name="in2" type="vector4" value="-0.1, 0.8, 0.05, 0.0" />
      <input name="in3" type="vector4" value="0.15, -0.1, 0.7, 0.0" />
      <input name="in4" type="vector4" value="0.2, 0.1, 0.15, 1.0" />
    </creatematrix>
    <transformmatrix name="tm" type="vector3">
      <input name="in" type="vector3" nodename="v3" />
      <input name="mat" type="matrix44" nodename="cm" />
    </transformmatrix>
    <convert name="out_col" type="color3">
      <input name="in" type="vector3" nodename="tm" />
    </convert>
    <output name="out" type="color3" nodename="out_col" />
  </nodegraph>
</materialx>""",
}


_COMBINED_GRAPH = """<?xml version="1.0"?>
<materialx version="1.39">
  <nodegraph name="NG_test">
    <texcoord name="uv" type="vector2" />
    <rotate2d name="r2" type="vector2">
      <input name="in" type="vector2" nodename="uv" />
      <input name="amount" type="float" value="30.0" />
    </rotate2d>
    <creatematrix name="cm33" type="matrix33">
      <input name="in1" type="vector3" value="0.8, 0.1, 0.0" />
      <input name="in2" type="vector3" value="-0.1, 0.8, 0.0" />
      <input name="in3" type="vector3" value="0.1, 0.1, 1.0" />
    </creatematrix>
    <transformmatrix name="tm2" type="vector2">
      <input name="in" type="vector2" nodename="r2" />
      <input name="mat" type="matrix33" nodename="cm33" />
    </transformmatrix>
    <separate2 name="sep" type="multioutput">
      <input name="in" type="vector2" nodename="tm2" />
    </separate2>
    <combine3 name="v3" type="vector3">
      <input name="in1" type="float" nodename="sep" output="outx" />
      <input name="in2" type="float" nodename="sep" output="outy" />
      <input name="in3" type="float" value="0.8" />
    </combine3>
    <rotate3d name="r3" type="vector3">
      <input name="in" type="vector3" nodename="v3" />
      <input name="amount" type="float" value="25.0" />
      <input name="axis" type="vector3" value="0.0, 1.0, 1.0" />
    </rotate3d>
    <creatematrix name="cm34" type="matrix44">
      <input name="in1" type="vector3" value="0.9, 0.0, 0.0" />
      <input name="in2" type="vector3" value="0.0, 0.9, 0.0" />
      <input name="in3" type="vector3" value="0.0, 0.0, 0.9" />
      <input name="in4" type="vector3" value="0.05, 0.05, 0.05" />
    </creatematrix>
    <transformmatrix name="tm3a" type="vector3">
      <input name="in" type="vector3" nodename="r3" />
      <input name="mat" type="matrix44" nodename="cm34" />
    </transformmatrix>
    <creatematrix name="cm44" type="matrix44">
      <input name="in1" type="vector4" value="1.0, 0.0, 0.0, 0.0" />
      <input name="in2" type="vector4" value="0.0, 1.0, 0.0, 0.0" />
      <input name="in3" type="vector4" value="0.0, 0.0, 1.0, 0.0" />
      <input name="in4" type="vector4" value="0.02, 0.03, 0.04, 1.0" />
    </creatematrix>
    <transformmatrix name="tm3b" type="vector3">
      <input name="in" type="vector3" nodename="tm3a" />
      <input name="mat" type="matrix44" nodename="cm44" />
    </transformmatrix>
    <constant name="n_vec" type="vector3">
      <input name="value" type="vector3" value="0.0, 0.0, 1.0" />
    </constant>
    <constant name="t_vec" type="vector3">
      <input name="value" type="vector3" value="1.0, 0.0, 0.0" />
    </constant>
    <constant name="b_vec" type="vector3">
      <input name="value" type="vector3" value="0.0, 1.0, 0.0" />
    </constant>
    <normalmap name="nm_f" type="vector3">
      <input name="in" type="vector3" nodename="tm3b" />
      <input name="scale" type="float" value="1.2" />
      <input name="normal" type="vector3" nodename="n_vec" />
      <input name="tangent" type="vector3" nodename="t_vec" />
      <input name="bitangent" type="vector3" nodename="b_vec" />
    </normalmap>
    <normalmap name="nm_v2" type="vector3">
      <input name="in" type="vector3" nodename="nm_f" />
      <input name="scale" type="vector2" value="1.0, 0.8" />
      <input name="normal" type="vector3" nodename="n_vec" />
      <input name="tangent" type="vector3" nodename="t_vec" />
      <input name="bitangent" type="vector3" nodename="b_vec" />
    </normalmap>
    <convert name="out_col" type="color3">
      <input name="in" type="vector3" nodename="nm_v2" />
    </convert>
    <output name="out" type="color3" nodename="out_col" />
  </nodegraph>
</materialx>"""


@pytest.fixture(scope='module')
def generated_override_dir(tmp_path_factory) -> Path:
    """Generate both genglsl and genosl override libraries into a temp dir."""
    out_dir = tmp_path_factory.mktemp('mtlx_stdlib_math')
    for ctx_cls in (GlslGeneratorContext, OslGeneratorContext):
        with ctx_cls(_BASE_NAME, out_dir, impl_only=True) as ctx:
            stdlib_math.generate_all(ctx)
    return out_dir


def _load_library(
    override_dir: Path | None = None,
    target: str | None = None,
) -> tuple[mx.Document, mx.FileSearchPath]:
    """Load stock MaterialX stdlib, optionally overridden by Metashade."""
    lib = mx.createDocument()
    search_path = mx.getDefaultDataSearchPath()
    if override_dir is not None:
        search_path.append(mx.FilePath(str(override_dir)))
        # Load Metashade overrides first so NodeDef::getImplementation picks
        # them ahead of the stock implementations.
        targets = (target,) if target is not None else ('genglsl', 'genosl')
        for tgt in targets:
            impl_mtlx = override_dir / f'{_BASE_NAME}_{tgt}_impl.mtlx'
            mx.loadLibrary(str(impl_mtlx), lib)
    mx.loadLibraries(mx.getDefaultDataLibraryFolders(), search_path, lib)
    return lib, search_path


def _generate_shader(
    graph_xml: str,
    target: str,
    override_dir: Path | None = None,
):
    """Generate a MaterialX Shader for ``NG_test.out``."""
    lib, search_path = _load_library(override_dir, target)
    doc = mx.createDocument()
    doc.importLibrary(lib)
    mx.readFromXmlString(doc, graph_xml)

    if target == 'genglsl':
        shadergen = mxglsl.GlslShaderGenerator.create()
    elif target == 'genosl':
        shadergen = mxosl.OslShaderGenerator.create()
    else:
        raise ValueError(f'Unsupported target: {target}')

    gen_ctx = mxshader.GenContext(shadergen)
    gen_ctx.registerSourceCodeSearchPath(search_path)
    out = doc.getNodeGraph('NG_test').getOutput('out')
    return shadergen.generate('test_shader', out, gen_ctx), lib


def _validate_glsl_fragment(source_code: str) -> None:
    """Compile GLSL fragment shader source with glslangValidator."""
    glslang_bin = shutil.which('glslangValidator')
    if glslang_bin is None:
        pytest.skip('glslangValidator not found in PATH')

    with tempfile.NamedTemporaryFile('w', suffix='.frag', delete=False) as f:
        f.write(source_code)
        frag_path = Path(f.name)

    try:
        result = subprocess.run(
            [glslang_bin, '-S', 'frag', str(frag_path)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, (
            f'glslangValidator failed:\n{result.stdout}\n{result.stderr}'
        )
    finally:
        frag_path.unlink(missing_ok=True)


@pytest.mark.parametrize(
    'ctx_cls, target',
    [(GlslTestContext, 'genglsl'), (OslTestContext, 'genosl')],
    ids=['genglsl', 'genosl'],
)
def test_generate_stdlib_math_overrides(ctx_cls, target):
    """Generate impl-only override libraries and RefDiff against baselines."""
    with ctx_cls(
        base_name=_BASE_NAME,
        impl_only=True,
        subdir=_SUBDIR,
    ) as ctx:
        stdlib_math.generate_all(ctx)

        impls = {
            impl.getNodeDefString(): impl
            for impl in ctx._impl_doc.getImplementations()
        }
        assert set(impls.keys()) == set(stdlib_math.OVERRIDDEN_NODEDEFS.keys())
        for nd_name, expected_func in stdlib_math.OVERRIDDEN_NODEDEFS.items():
            impl = impls[nd_name]
            assert impl.getTarget() == target
            assert impl.getFunction() == expected_func
            assert impl.getFile() == ctx._src_file_name


@pytest.mark.parametrize(
    'nodedef_name, expected_func',
    list(stdlib_math.OVERRIDDEN_NODEDEFS.items()),
    ids=list(stdlib_math.OVERRIDDEN_NODEDEFS.keys()),
)
def test_glsl_override_compiles(
    generated_override_dir: Path,
    nodedef_name: str,
    expected_func: str,
):
    """Verify every overridden nodedef wins in genglsl and passes glslang."""
    shader, lib = _generate_shader(
        _NODEDEF_GRAPHS[nodedef_name],
        target='genglsl',
        override_dir=generated_override_dir,
    )
    resolved_impl = lib.getNodeDef(nodedef_name).getImplementation('genglsl')
    assert resolved_impl is not None
    assert resolved_impl.getFunction() == expected_func

    ps_code = shader.getSourceCode(mxshader.PIXEL_STAGE)
    assert f'void {expected_func}(' in ps_code
    assert f'{expected_func}(' in ps_code.split('void main()')[1]
    _validate_glsl_fragment(ps_code)


@pytest.mark.parametrize(
    'nodedef_name, expected_func',
    list(stdlib_math.OVERRIDDEN_NODEDEFS.items()),
    ids=list(stdlib_math.OVERRIDDEN_NODEDEFS.keys()),
)
def test_osl_override_generates(
    generated_override_dir: Path,
    nodedef_name: str,
    expected_func: str,
):
    """Verify every overridden nodedef wins in genosl and references func."""
    shader, lib = _generate_shader(
        _NODEDEF_GRAPHS[nodedef_name],
        target='genosl',
        override_dir=generated_override_dir,
    )
    resolved_impl = lib.getNodeDef(nodedef_name).getImplementation('genosl')
    assert resolved_impl is not None
    assert resolved_impl.getFunction() == expected_func

    osl_code = shader.getSourceCode(mxshader.PIXEL_STAGE)
    assert f'void {expected_func}(' in osl_code
    assert f'{expected_func}(' in osl_code.split('shader test_shader')[1]


def test_combined_graph_both_targets(generated_override_dir: Path):
    """Verify all 9 overridden nodedefs work together in a single graph."""
    glsl_shader, _ = _generate_shader(
        _COMBINED_GRAPH,
        target='genglsl',
        override_dir=generated_override_dir,
    )
    ps_code = glsl_shader.getSourceCode(mxshader.PIXEL_STAGE)
    main_body = ps_code.split('void main()')[1]
    for func_name in stdlib_math.OVERRIDDEN_NODEDEFS.values():
        assert ps_code.count(f'void {func_name}(') == 1
        assert f'{func_name}(' in main_body
    _validate_glsl_fragment(ps_code)

    osl_shader, _ = _generate_shader(
        _COMBINED_GRAPH,
        target='genosl',
        override_dir=generated_override_dir,
    )
    osl_code = osl_shader.getSourceCode(mxshader.PIXEL_STAGE)
    shader_body = osl_code.split('shader test_shader')[1]
    for func_name in stdlib_math.OVERRIDDEN_NODEDEFS.values():
        assert osl_code.count(f'void {func_name}(') == 1
        assert f'{func_name}(' in shader_body


def _render_graph_rgb(
    renderer,
    graph_xml: str,
    override_dir: Path | None = None,
) -> tuple[list[float], str]:
    """Render ``NG_test.out`` in texture space and return flat RGB floats."""
    shader, _ = _generate_shader(
        graph_xml,
        target='genglsl',
        override_dir=override_dir,
    )
    renderer.createProgram(shader)
    renderer.renderTextureSpace(mx.Vector2(0.0, 0.0), mx.Vector2(1.0, 1.0))
    image = renderer.captureImage(None)
    width = image.getWidth()
    height = image.getHeight()
    pixels: list[float] = []
    for y in range(height):
        for x in range(width):
            color = image.getTexelColor(x, y)
            pixels.extend((color[0], color[1], color[2]))
    return pixels, shader.getSourceCode(mxshader.PIXEL_STAGE)


@pytest.fixture(scope='module')
def glsl_renderer():
    """Create a headless LLVMpipe/OpenGL GlslRenderer, skipping if unavailable."""
    mxrender = pytest.importorskip('MaterialX.PyMaterialXRender')
    mxrenderglsl = pytest.importorskip('MaterialX.PyMaterialXRenderGlsl')

    if not os.environ.get('DISPLAY'):
        pytest.skip('DISPLAY not set; run under xvfb-run for GLSL rendering')

    try:
        renderer = mxrenderglsl.GlslRenderer.create(
            64, 64, mxrender.BaseType.FLOAT
        )
        renderer.initialize()
        image_handler = mxrenderglsl.GLTextureHandler.create(
            mxrender.StbImageLoader.create()
        )
        renderer.setImageHandler(image_handler)
    except Exception as exc:
        pytest.skip(f'GlslRenderer initialization unavailable: {exc}')

    return renderer


_RENDER_CASES: list[tuple[str, str, tuple[str, ...]]] = [
    (
        'rotate2d',
        _NODEDEF_GRAPHS['ND_rotate2d_vector2'],
        ('mx_metashade_rotate2d_vector2',),
    ),
    (
        'rotate3d',
        _NODEDEF_GRAPHS['ND_rotate3d_vector3'],
        ('mx_metashade_rotate3d_vector3',),
    ),
    (
        'normalmap_vector2',
        _NODEDEF_GRAPHS['ND_normalmap_vector2'],
        ('mx_metashade_normalmap_vector2',),
    ),
    (
        'normalmap_float',
        _NODEDEF_GRAPHS['ND_normalmap_float'],
        ('mx_metashade_normalmap_float', 'mx_metashade_normalmap_vector2'),
    ),
    (
        'transformmatrix_v2m3',
        _NODEDEF_GRAPHS['ND_transformmatrix_vector2M3'],
        ('mx_metashade_transformmatrix_vector2M3',),
    ),
    (
        'transformmatrix_v3m4',
        _NODEDEF_GRAPHS['ND_transformmatrix_vector3M4'],
        ('mx_metashade_transformmatrix_vector3M4',),
    ),
    (
        'creatematrix_v3_m33',
        _NODEDEF_GRAPHS['ND_creatematrix_vector3_matrix33'],
        (
            'mx_metashade_creatematrix_vector3_matrix33',
            'mx_metashade_transformmatrix_vector2M3',
        ),
    ),
    (
        'creatematrix_v3_m44',
        _NODEDEF_GRAPHS['ND_creatematrix_vector3_matrix44'],
        (
            'mx_metashade_creatematrix_vector3_matrix44',
            'mx_metashade_transformmatrix_vector3M4',
        ),
    ),
    (
        'creatematrix_v4_m44',
        _NODEDEF_GRAPHS['ND_creatematrix_vector4_matrix44'],
        (
            'mx_metashade_creatematrix_vector4_matrix44',
            'mx_metashade_transformmatrix_vector3M4',
        ),
    ),
    (
        'combined_all_9',
        _COMBINED_GRAPH,
        tuple(stdlib_math.OVERRIDDEN_NODEDEFS.values()),
    ),
]


@pytest.mark.parametrize(
    'case_name, graph_xml, expected_funcs',
    _RENDER_CASES,
    ids=[case[0] for case in _RENDER_CASES],
)
def test_render_pixel_diff_vs_stock(
    glsl_renderer,
    generated_override_dir: Path,
    case_name: str,
    graph_xml: str,
    expected_funcs: tuple[str, ...],
):
    """Render stock vs Metashade-overridden GLSL via LLVMpipe and diff pixels."""
    stock_pixels, stock_ps = _render_graph_rgb(glsl_renderer, graph_xml)
    ms_pixels, ms_ps = _render_graph_rgb(
        glsl_renderer, graph_xml, override_dir=generated_override_dir
    )

    for func_name in expected_funcs:
        assert func_name not in stock_ps
        assert func_name in ms_ps

    assert len(stock_pixels) == len(ms_pixels) == 64 * 64 * 3
    # Ensure rendered output is non-constant (graph genuinely varies over UV).
    assert max(stock_pixels) - min(stock_pixels) > 1e-3

    diffs = [abs(a - b) for a, b in zip(stock_pixels, ms_pixels)]
    max_abs_diff = max(diffs)
    mean_abs_diff = sum(diffs) / len(diffs)
    print(
        f'[{case_name}] max_abs_diff={max_abs_diff:.6e}, '
        f'mean_abs_diff={mean_abs_diff:.6e}'
    )
    assert max_abs_diff < 1e-5, (
        f'{case_name}: pixel diff too large '
        f'(max={max_abs_diff}, mean={mean_abs_diff})'
    )
