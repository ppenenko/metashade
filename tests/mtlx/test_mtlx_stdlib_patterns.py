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
Tests for Metashade MaterialX stdlib pattern & flake overrides:
- ``ramplr``, ``ramptb``, ``splitlr``, ``splittb`` (all 6 typed overloads each)
- ``flake2d``, ``flake3d`` (multi-output procedural flake nodes)

Covers:
1. Reference-baseline generation for both ``genglsl`` and ``genosl``
   (``impl_only=True`` overrides).
2. MaterialX OSL custom struct types (``vector2``, ``vector4``, ``color4``).
3. ``GlslShaderGenerator`` codegen + ``glslangValidator`` compilation for every
   overridden ``ND_*`` nodedef (26/26).
4. ``OslShaderGenerator`` codegen and syntax sanity checks for every overridden
   ``ND_*`` nodedef (26/26).
5. LLVMpipe GLSL render pixel-diff verification against stock MaterialX for
   all pattern nodes and all outputs of ``flake2d`` / ``flake3d``.
"""

from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

mx = pytest.importorskip("MaterialX")
mx_gen = pytest.importorskip("MaterialX.PyMaterialXGenShader")
mx_glsl = pytest.importorskip("MaterialX.PyMaterialXGenGlsl")
mx_osl = pytest.importorskip("MaterialX.PyMaterialXGenOsl")

from metashade.mtlx.generate import GlslGeneratorContext, OslGeneratorContext
from metashade.mtlx.stdlib import (
    FLAKE_NODES,
    OVERRIDDEN_NODEDEFS,
    PATTERN_TYPES,
    RAMP_NODES,
    SPLIT_NODES,
    func_name_for_nodedef,
    generate_patterns,
)
from metashade.mtlx.util.testing import (
    GlslTestContext,
    OslTestContext,
)

_LIB_BASE_NAME = "metashade_stdlib_patterns"
_SUBDIR = "stdlib_patterns"


# ---------------------------------------------------------------------------
# Helpers for building test MaterialX graphs and loading override libraries
# ---------------------------------------------------------------------------

def _load_doc(override_mtlx: Path | None = None) -> mx.Document:
    """Create a MaterialX document with stock stdlib and optional override.

    The override library is imported *before* stock libraries so that
    ``NodeDef.getImplementation(target)`` resolves the Metashade ``IM_*``
    implementation first.
    """
    doc = mx.createDocument()
    if override_mtlx is not None:
        override_doc = mx.createDocument()
        mx.readFromXmlFile(override_doc, str(override_mtlx))
        doc.importLibrary(override_doc)

    search_path = mx.getDefaultDataSearchPath()
    mx.loadLibraries(mx.getDefaultDataLibraryFolders(), search_path, doc)
    return doc


def _make_search_path(override_dir: Path | None = None) -> mx.FileSearchPath:
    search_path = mx.getDefaultDataSearchPath()
    if override_dir is not None:
        search_path.prepend(str(override_dir))
    return search_path


def _sample_values(mtlx_type: str):
    """Return a pair of distinct non-zero MaterialX values for *mtlx_type*."""
    if mtlx_type == "float":
        return 0.15, 0.85
    if mtlx_type == "color3":
        return mx.Color3(0.9, 0.2, 0.1), mx.Color3(0.1, 0.4, 0.95)
    if mtlx_type == "color4":
        return mx.Color4(0.9, 0.2, 0.1, 0.25), mx.Color4(0.1, 0.4, 0.95, 0.9)
    if mtlx_type == "vector2":
        return mx.Vector2(0.8, 0.15), mx.Vector2(0.2, 0.9)
    if mtlx_type == "vector3":
        return mx.Vector3(0.85, 0.15, 0.3), mx.Vector3(0.15, 0.75, 0.9)
    if mtlx_type == "vector4":
        return mx.Vector4(0.85, 0.15, 0.3, 0.2), mx.Vector4(0.15, 0.75, 0.9, 0.95)
    raise ValueError(f"Unsupported type: {mtlx_type}")


def _set_input(node: mx.Node, name: str, value, mtlx_type: str) -> None:
    inp = node.addInput(name, mtlx_type)
    inp.setValue(value, mtlx_type)


def _add_pattern_output(
    doc: mx.Document,
    nodedef_name: str,
    flake_output: str | None = None,
    explicit_tbn: bool = False,
) -> mx.Output:
    """Build a nodegraph exercising *nodedef_name* and return its output.

    For ``flake2d``/``flake3d``:
    - If *flake_output* is ``None``, all four outputs (``id``, ``rand``,
      ``presence``, ``flakenormal``) are wired into a combined ``color4``
      output so shader generation exercises every output parameter.
    - If *flake_output* is one of ``'flakenormal'``, ``'presence'``,
      ``'rand'``, ``'id'``, returns an output representing that port (mapped
      into ``[0, 1]`` where appropriate for rendering).
    """
    ng = doc.addNodeGraph(f"NG_test_{nodedef_name}")
    nd = doc.getNodeDef(nodedef_name)
    assert nd is not None, f"Missing stock nodedef {nodedef_name}"
    category = nd.getNodeString()

    if category in (*RAMP_NODES, *SPLIT_NODES):
        mtlx_type = nodedef_name.rsplit("_", 1)[1]
        v_a, v_b = _sample_values(mtlx_type)
        node = ng.addNode(category, "pat", mtlx_type)
        if category in ("ramplr", "splitlr"):
            _set_input(node, "valuel", v_a, mtlx_type)
            _set_input(node, "valuer", v_b, mtlx_type)
        else:
            _set_input(node, "valuet", v_a, mtlx_type)
            _set_input(node, "valueb", v_b, mtlx_type)
        if category in SPLIT_NODES:
            _set_input(node, "center", 0.42, "float")

        out = ng.addOutput("out", mtlx_type)
        out.setNodeName(node.getName())
        return out

    if category in FLAKE_NODES:
        flake = ng.addNode(category, "fl", "multioutput")
        _set_input(flake, "size", 0.12, "float")
        _set_input(flake, "roughness", 0.25, "float")
        _set_input(flake, "coverage", 0.65, "float")
        if explicit_tbn:
            # renderTextureSpace draws a 2D quad without vertex TBN streams;
            # connect constant vector3 nodes (plain input values don't override
            # defaultgeomprop bindings in MaterialX).
            for port_name, vec in (
                ("normal", mx.Vector3(0.0, 0.0, 1.0)),
                ("tangent", mx.Vector3(1.0, 0.0, 0.0)),
                ("bitangent", mx.Vector3(0.0, 1.0, 0.0)),
            ):
                c_node = ng.addNode("constant", f"tbn_{port_name}", "vector3")
                _set_input(c_node, "value", vec, "vector3")
                flake.addInput(port_name, "vector3").setNodeName(c_node.getName())

        if category == "flake3d":
            # Construct a 3D coordinate varying across all three axes from UV0
            # so texture-space quad renders exercise full 3D flake cells.
            uv = ng.addNode("texcoord", "uv", "vector2")
            ux = ng.addNode("extract", "ux", "float")
            ux.addInput("in", "vector2").setNodeName(uv.getName())
            _set_input(ux, "index", 0, "integer")
            uy = ng.addNode("extract", "uy", "float")
            uy.addInput("in", "vector2").setNodeName(uv.getName())
            _set_input(uy, "index", 1, "integer")
            uz_add = ng.addNode("add", "uz", "float")
            uz_add.addInput("in1", "float").setNodeName(ux.getName())
            uz_add.addInput("in2", "float").setNodeName(uy.getName())
            pos = ng.addNode("combine3", "pos3", "vector3")
            pos.addInput("in1", "float").setNodeName(ux.getName())
            pos.addInput("in2", "float").setNodeName(uy.getName())
            pos.addInput("in3", "float").setNodeName(uz_add.getName())
            flake.addInput("position", "vector3").setNodeName(pos.getName())

        if flake_output == "flakenormal":
            out = ng.addOutput("out", "vector3")
            out.setNodeName(flake.getName())
            out.setOutputString("flakenormal")
            return out

        if flake_output in ("presence", "rand"):
            out = ng.addOutput("out", "float")
            out.setNodeName(flake.getName())
            out.setOutputString(flake_output)
            return out

        if flake_output == "id":
            # Convert integer id in [0, 2^24 - 1] to float in [0, 1].
            id_f = ng.addNode("convert", "id_f", "float")
            id_in = id_f.addInput("in", "integer")
            id_in.setNodeName(flake.getName())
            id_in.setOutputString("id")
            id_norm = ng.addNode("divide", "id_norm", "float")
            id_norm.addInput("in1", "float").setNodeName(id_f.getName())
            _set_input(id_norm, "in2", 16777215.0, "float")
            out = ng.addOutput("out", "float")
            out.setNodeName(id_norm.getName())
            return out

        # Default (None): combine all 4 outputs so every output port is live.
        id_f = ng.addNode("convert", "id_f", "float")
        id_in = id_f.addInput("in", "integer")
        id_in.setNodeName(flake.getName())
        id_in.setOutputString("id")
        id_norm = ng.addNode("divide", "id_norm", "float")
        id_norm.addInput("in1", "float").setNodeName(id_f.getName())
        _set_input(id_norm, "in2", 16777215.0, "float")

        fn_c = ng.addNode("convert", "fn_c", "color3")
        fn_in = fn_c.addInput("in", "vector3")
        fn_in.setNodeName(flake.getName())
        fn_in.setOutputString("flakenormal")

        # Mix presence & rand & normalized id into alpha channel so nothing is
        # dead-code-eliminated.
        pr = ng.addNode("add", "pr", "float")
        pr_a = pr.addInput("in1", "float")
        pr_a.setNodeName(flake.getName())
        pr_a.setOutputString("presence")
        pr_b = pr.addInput("in2", "float")
        pr_b.setNodeName(flake.getName())
        pr_b.setOutputString("rand")

        alpha = ng.addNode("add", "alpha", "float")
        alpha.addInput("in1", "float").setNodeName(pr.getName())
        alpha.addInput("in2", "float").setNodeName(id_norm.getName())

        comb = ng.addNode("combine2", "comb", "color4")
        comb.addInput("in1", "color3").setNodeName(fn_c.getName())
        comb.addInput("in2", "float").setNodeName(alpha.getName())

        out = ng.addOutput("out", "color4")
        out.setNodeName(comb.getName())
        return out

    raise ValueError(f"Unexpected nodedef: {nodedef_name}")


def _to_renderable_output(ng: mx.NodeGraph, out: mx.Output) -> mx.Output:
    """Wrap any typed output into ``color4`` for GLSL texture-space rendering."""
    t = out.getType()
    if t == "color4":
        return out

    src_node = out.getNodeName()
    src_port = out.getOutputString()

    def _connect(inp: mx.Input) -> None:
        inp.setNodeName(src_node)
        if src_port:
            inp.setOutputString(src_port)

    if t == "color3":
        c = ng.addNode("combine2", "render_c4", "color4")
        _connect(c.addInput("in1", "color3"))
        _set_input(c, "in2", 1.0, "float")
    elif t == "float":
        c = ng.addNode("convert", "render_c4", "color4")
        _connect(c.addInput("in", "float"))
    elif t == "vector2":
        c3 = ng.addNode("convert", "render_v3", "vector3")
        _connect(c3.addInput("in", "vector2"))
        c = ng.addNode("convert", "render_c4", "color4")
        c.addInput("in", "vector3").setNodeName(c3.getName())
    elif t == "vector3":
        c = ng.addNode("convert", "render_c4", "color4")
        _connect(c.addInput("in", "vector3"))
    elif t == "vector4":
        c = ng.addNode("convert", "render_c4", "color4")
        _connect(c.addInput("in", "vector4"))
    else:
        raise ValueError(f"Cannot convert {t} to color4")

    render_out = ng.addOutput("render_out", "color4")
    render_out.setNodeName(c.getName())
    return render_out


def _find_glslang() -> str:
    exe = shutil.which("glslangValidator") or shutil.which("glslang")
    if exe is None:
        pytest.skip("glslangValidator / glslang not found in PATH")
    return exe


def _compile_glsl(src: str, stage: str, tmp_dir: Path, name: str) -> None:
    """Compile a MaterialX-generated GLSL stage with ``glslangValidator``."""
    exe = _find_glslang()
    ext = "frag" if stage == "pixel" else "vert"
    glsl_path = tmp_dir / f"{name}.{ext}"
    glsl_path.write_text(src)
    proc = subprocess.run(
        [exe, "-S", ext, str(glsl_path)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, (
        f"{exe} failed for {name} ({ext}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )


def _check_balanced_delimiters(code: str) -> None:
    """Verify balanced ``{}`` and ``()`` outside comments and strings."""
    # Strip line comments and string literals
    stripped = re.sub(r"//.*", "", code)
    stripped = re.sub(r'"(?:\\.|[^"\\])*"', '""', stripped)
    stack: list[str] = []
    pairs = {"}": "{", ")": "("}
    for ch in stripped:
        if ch in "{(":
            stack.append(ch)
        elif ch in "})":
            assert stack and stack[-1] == pairs[ch], (
                f"Unbalanced delimiter {ch!r}"
            )
            stack.pop()
    assert not stack, f"Unclosed delimiters: {stack}"


# ---------------------------------------------------------------------------
# 1. Library generation & RefDiffer baseline tests (genglsl + genosl)
# ---------------------------------------------------------------------------

class TestGenerateStdlibPatterns:
    """Generate impl_only=True stdlib pattern overrides and RefDiff them."""

    @pytest.mark.parametrize(
        "ctx_cls",
        [GlslTestContext, OslTestContext],
        ids=["glsl", "osl"],
    )
    def test_generate_patterns(self, ctx_cls):
        with ctx_cls(
            base_name=_LIB_BASE_NAME,
            impl_only=True,
            subdir=_SUBDIR,
        ) as ctx:
            overridden = generate_patterns(ctx)
        assert tuple(overridden) == OVERRIDDEN_NODEDEFS
        assert len(overridden) == 26


# ---------------------------------------------------------------------------
# 2. MaterialX OSL custom dtype tests (vector2, vector4, color4)
# ---------------------------------------------------------------------------

class TestOslMtlxTypes:
    """Verify vector2, vector4, and color4 support in OslGeneratorContext."""

    def test_osl_mtlx_vector_and_color4(self, tmp_path):
        with OslGeneratorContext("osl_types_check", tmp_path, impl_only=True) as ctx:
            sh = ctx._sh
            with sh.function("check_types", sh.Float)(
                v2=sh.Float2,
                v4=sh.Float4,
                c4=sh.RgbaF,
                t=sh.Float,
            ):
                sh.v2_len = sh.v2.length()
                sh.v4_n = sh.v4.normalize()
                sh.c4_mixed = sh.t.lerp(sh.c4, sh.RgbaF((0.1, 0.2, 0.3, 1.0)))
                sh.c4_a = sh.c4_mixed.a
                sh.c4_r = sh.c4_mixed.rgb.r
                with pytest.raises(AttributeError):
                    _ = sh.v4.xy
                with pytest.raises(AttributeError):
                    _ = sh.c4.r
                sh.return_(sh.v2_len + sh.v4_n.w + sh.c4_a + sh.c4_r)

        osl_code = (tmp_path / "osl_types_check_genosl_impl.osl").read_text()
        assert "vector2 v2" in osl_code
        assert "vector4 v4" in osl_code
        assert "color4 c4" in osl_code
        assert "length(v2)" in osl_code
        assert "normalize(v4)" in osl_code
        assert "color4(color(0.1, 0.2, 0.3), 1.0)" in osl_code
        assert "c4_mixed.rgb.r" in osl_code
        assert "c4_mixed.a" in osl_code


# ---------------------------------------------------------------------------
# Fixtures generating temporary override libraries for shader-gen tests
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def generated_override_dir(tmp_path_factory) -> Path:
    out_dir = tmp_path_factory.mktemp("mtlx_stdlib_patterns")
    with GlslGeneratorContext(_LIB_BASE_NAME, out_dir, impl_only=True) as ctx:
        generate_patterns(ctx)
    with OslGeneratorContext(_LIB_BASE_NAME, out_dir, impl_only=True) as ctx:
        generate_patterns(ctx)
    return out_dir


# ---------------------------------------------------------------------------
# 3. GlslShaderGenerator + glslangValidator verification for all 26 NodeDefs
# ---------------------------------------------------------------------------

class TestGlslShaderGenAndCompile:
    """Every overridden nodedef must win over stock, generate GLSL, and compile."""

    @pytest.mark.parametrize("nodedef_name", OVERRIDDEN_NODEDEFS)
    def test_glsl_codegen_and_compile(
        self, generated_override_dir: Path, tmp_path: Path, nodedef_name: str
    ):
        override_mtlx = (
            generated_override_dir / f"{_LIB_BASE_NAME}_genglsl_impl.mtlx"
        )
        doc = _load_doc(override_mtlx)

        nd = doc.getNodeDef(nodedef_name)
        assert nd is not None
        impl = nd.getImplementation("genglsl")
        assert impl is not None
        expected_func = func_name_for_nodedef(nodedef_name)
        assert impl.getFunction() == expected_func, (
            f"Expected Metashade override {expected_func} to win for "
            f"{nodedef_name}, got {impl.getFunction()}"
        )

        out = _add_pattern_output(doc, nodedef_name)
        gen = mx_glsl.GlslShaderGenerator.create()
        ctx = mx_gen.GenContext(gen)
        ctx.registerSourceCodeSearchPath(
            _make_search_path(generated_override_dir)
        )
        shader = gen.generate(f"shader_{nodedef_name}", out, ctx)

        pixel_src = shader.getSourceCode("pixel")
        vertex_src = shader.getSourceCode("vertex")

        assert f"void {expected_func}(" in pixel_src
        assert f"{expected_func}(" in pixel_src.split(f"void {expected_func}(")[1]

        _compile_glsl(pixel_src, "pixel", tmp_path, nodedef_name)
        _compile_glsl(vertex_src, "vertex", tmp_path, nodedef_name)


# ---------------------------------------------------------------------------
# 4. OslShaderGenerator verification for all 26 NodeDefs
# ---------------------------------------------------------------------------

class TestOslShaderGen:
    """Every overridden nodedef must win over stock and generate valid OSL."""

    @pytest.mark.parametrize("nodedef_name", OVERRIDDEN_NODEDEFS)
    def test_osl_codegen(
        self, generated_override_dir: Path, nodedef_name: str
    ):
        override_mtlx = (
            generated_override_dir / f"{_LIB_BASE_NAME}_genosl_impl.mtlx"
        )
        doc = _load_doc(override_mtlx)

        nd = doc.getNodeDef(nodedef_name)
        assert nd is not None
        impl = nd.getImplementation("genosl")
        assert impl is not None
        expected_func = func_name_for_nodedef(nodedef_name)
        assert impl.getFunction() == expected_func, (
            f"Expected Metashade override {expected_func} to win for "
            f"{nodedef_name}, got {impl.getFunction()}"
        )

        out = _add_pattern_output(doc, nodedef_name)
        gen = mx_osl.OslShaderGenerator.create()
        ctx = mx_gen.GenContext(gen)
        ctx.registerSourceCodeSearchPath(
            _make_search_path(generated_override_dir)
        )
        shader = gen.generate(f"shader_{nodedef_name}", out, ctx)
        osl_src = shader.getSourceCode("pixel")

        assert f"void {expected_func}(" in osl_src
        assert f"{expected_func}(" in osl_src.split(f"void {expected_func}(")[1]
        assert "output " in osl_src

        # Sanity check: no GLSL-only syntax leaked into generated OSL.
        for glsl_only in ("vec2(", "vec3(", "vec4(", "dFdx(", "dFdy(", "mx_cell_noise_"):
            assert glsl_only not in osl_src, (
                f"GLSL token {glsl_only!r} leaked into OSL for {nodedef_name}"
            )
        _check_balanced_delimiters(osl_src)


# ---------------------------------------------------------------------------
# 5. LLVMpipe GLSL render parity verification vs stock MaterialX
# ---------------------------------------------------------------------------

_RENDER_CASES = [
    ("ND_ramplr_float", None),
    ("ND_ramplr_color3", None),
    ("ND_ramplr_color4", None),
    ("ND_ramplr_vector2", None),
    ("ND_ramplr_vector3", None),
    ("ND_ramplr_vector4", None),
    ("ND_ramptb_float", None),
    ("ND_ramptb_color3", None),
    ("ND_ramptb_color4", None),
    ("ND_ramptb_vector2", None),
    ("ND_ramptb_vector3", None),
    ("ND_ramptb_vector4", None),
    ("ND_splitlr_float", None),
    ("ND_splitlr_color3", None),
    ("ND_splitlr_color4", None),
    ("ND_splitlr_vector2", None),
    ("ND_splitlr_vector3", None),
    ("ND_splitlr_vector4", None),
    ("ND_splittb_float", None),
    ("ND_splittb_color3", None),
    ("ND_splittb_color4", None),
    ("ND_splittb_vector2", None),
    ("ND_splittb_vector3", None),
    ("ND_splittb_vector4", None),
    ("ND_flake2d", "flakenormal"),
    ("ND_flake2d", "presence"),
    ("ND_flake2d", "rand"),
    ("ND_flake2d", "id"),
    ("ND_flake3d", "flakenormal"),
    ("ND_flake3d", "presence"),
    ("ND_flake3d", "rand"),
    ("ND_flake3d", "id"),
]


@pytest.fixture(scope="module")
def glsl_renderer():
    mx_render = pytest.importorskip("MaterialX.PyMaterialXRender")
    mx_render_glsl = pytest.importorskip("MaterialX.PyMaterialXRenderGlsl")
    if not os.environ.get("DISPLAY"):
        pytest.skip("No X11 DISPLAY available for GLSL rendering (run under xvfb-run)")
    try:
        renderer = mx_render_glsl.GlslRenderer.create(
            128, 128, mx_render.BaseType.FLOAT
        )
        renderer.initialize()
        renderer.setImageHandler(
            mx_render_glsl.GLTextureHandler.create(
                mx_render.StbImageLoader.create()
            )
        )
    except Exception as exc:
        pytest.skip(f"OpenGL context unavailable: {exc}")
    return renderer


def _render_graph(
    renderer,
    nodedef_name: str,
    flake_output: str | None,
    override_dir: Path | None,
) -> tuple[list[tuple[float, float, float, float]], str]:
    override_mtlx = (
        override_dir / f"{_LIB_BASE_NAME}_genglsl_impl.mtlx"
        if override_dir is not None
        else None
    )
    doc = _load_doc(override_mtlx)
    out = _add_pattern_output(
        doc, nodedef_name, flake_output=flake_output, explicit_tbn=True
    )
    render_out = _to_renderable_output(out.getParent(), out)

    gen = mx_glsl.GlslShaderGenerator.create()
    ctx = mx_gen.GenContext(gen)
    ctx.registerSourceCodeSearchPath(_make_search_path(override_dir))
    shader = gen.generate(f"render_{nodedef_name}", render_out, ctx)

    renderer.createProgram(shader)
    renderer.validateInputs()
    renderer.renderTextureSpace(mx.Vector2(0.0, 0.0), mx.Vector2(1.0, 1.0))
    img = renderer.captureImage(None)

    w, h = img.getWidth(), img.getHeight()
    pixels: list[tuple[float, float, float, float]] = []
    for y in range(h):
        for x in range(w):
            c = img.getTexelColor(x, y)
            pixels.append((c[0], c[1], c[2], c[3]))
    return pixels, shader.getSourceCode("pixel")


class TestGlslRenderParity:
    """Pixel-diff Metashade GLSL overrides against stock MaterialX on LLVMpipe."""

    @pytest.mark.parametrize(
        "nodedef_name, flake_output",
        _RENDER_CASES,
        ids=[
            f"{nd}_{fo}" if fo else nd
            for nd, fo in _RENDER_CASES
        ],
    )
    def test_render_parity_vs_stock(
        self,
        glsl_renderer,
        generated_override_dir: Path,
        nodedef_name: str,
        flake_output: str | None,
    ):
        stock_pixels, stock_src = _render_graph(
            glsl_renderer, nodedef_name, flake_output, override_dir=None
        )
        ms_pixels, ms_src = _render_graph(
            glsl_renderer,
            nodedef_name,
            flake_output,
            override_dir=generated_override_dir,
        )

        expected_func = func_name_for_nodedef(nodedef_name)
        assert expected_func not in stock_src
        assert f"void {expected_func}(" in ms_src

        assert len(stock_pixels) == len(ms_pixels)
        assert all(
            math.isfinite(ch) for p in stock_pixels for ch in p
        ), f"Non-finite pixel in stock render for {nodedef_name} ({flake_output})"
        assert all(
            math.isfinite(ch) for p in ms_pixels for ch in p
        ), f"Non-finite pixel in Metashade render for {nodedef_name} ({flake_output})"

        diffs = [
            abs(a - b)
            for sp, mp in zip(stock_pixels, ms_pixels)
            for a, b in zip(sp, mp)
        ]
        max_diff = max(diffs)
        mean_diff = sum(diffs) / len(diffs)

        # Ensure the rendered pattern actually varies (not degenerate black).
        rgb_vals = [ch for p in stock_pixels for ch in p[:3]]
        assert max(rgb_vals) - min(rgb_vals) > 1e-3, (
            f"Rendered image for {nodedef_name} ({flake_output}) is constant"
        )

        assert max_diff < 1e-5, (
            f"Pixel diff too large for {nodedef_name} ({flake_output}): "
            f"max={max_diff:.3e}, mean={mean_diff:.3e}"
        )
        assert mean_diff < 1e-6, (
            f"Mean pixel diff too large for {nodedef_name} ({flake_output}): "
            f"max={max_diff:.3e}, mean={mean_diff:.3e}"
        )
