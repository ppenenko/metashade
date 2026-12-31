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
Tests for Metashade single-source MaterialX ``stdlib`` Color Adjustment and
Compositing overrides (``genglsl`` and ``genosl``).

Covers:
1. Reference-baseline generation for ``genglsl`` and ``genosl`` ``impl_only=True``
   override libraries (``metashade/mtlx/stdlib/color.py`` and
   ``metashade/mtlx/stdlib/compositing.py``).
2. OSL ``color4`` (``RgbaF``) and ``vector4`` (``Float4``) type-safety checks.
3. Exhaustive ``GlslShaderGenerator`` + ``glslangValidator`` verification for
   all 21 overridden ``ND_*`` nodedefs (confirming Metashade ``IM_*`` overrides
   win over stock).
4. Exhaustive ``OslShaderGenerator`` verification for all 21 overridden
   ``ND_*`` nodedefs (confirming Metashade function references & OSL syntax).
5. LLVMpipe GLSL render pixel-diff verification against stock MaterialX
   ``stdlib`` for all 21 overridden ``ND_*`` nodedefs (gated on ``DISPLAY`` and
   ``PyMaterialXRenderGlsl``).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

mx = pytest.importorskip("MaterialX")

from metashade.mtlx.generate import GlslGeneratorContext, OslGeneratorContext
from metashade.mtlx.stdlib import ALL_NODEDEFS, color, compositing
from metashade.mtlx.util.testing import GlslTestContext, OslTestContext

_SUBDIR = "stdlib_color_comp"

_MODULES = [
    pytest.param("color", color.generate, id="color"),
    pytest.param("compositing", compositing.generate, id="compositing"),
]

_TARGETS = [
    pytest.param(GlslTestContext, id="glsl"),
    pytest.param(OslTestContext, id="osl"),
]


# ---------------------------------------------------------------------------
# 1. Reference-baseline library generation (genglsl + genosl, impl_only=True)
# ---------------------------------------------------------------------------

class TestGenerateStdlibColorComp:
    @pytest.mark.parametrize("ctx_cls", _TARGETS)
    @pytest.mark.parametrize("mod_name, gen_fn", _MODULES)
    def test_generate_override_library(self, ctx_cls, mod_name, gen_fn):
        with ctx_cls(
            base_name=f"metashade_stdlib_{mod_name}",
            impl_only=True,
            subdir=_SUBDIR,
        ) as ctx:
            gen_fn(ctx)


# ---------------------------------------------------------------------------
# 2. OSL color4 / vector4 type-safety unit tests
# ---------------------------------------------------------------------------

class TestMtlxOslTypes:
    def test_color4_rejects_direct_rgb_channel_access(self, tmp_path):
        with OslGeneratorContext("osl_type_check", tmp_path, impl_only=True) as ctx:
            sh = ctx._sh
            with sh.function("f")(c=sh.RgbaF, out_=sh.Out(sh.Float)):
                with pytest.raises(AttributeError):
                    _ = sh.c.r
                with pytest.raises(AttributeError):
                    _ = sh.c.rgba
                sh.out_ = sh.c.rgb.r + sh.c.a

    def test_vector4_rejects_multi_component_swizzle(self, tmp_path):
        with OslGeneratorContext("osl_vec4_check", tmp_path, impl_only=True) as ctx:
            sh = ctx._sh
            with sh.function("f")(v=sh.Float4, out_=sh.Out(sh.Float)):
                with pytest.raises(AttributeError):
                    _ = sh.v.xy
                sh.out_ = sh.v.x + sh.v.y + sh.v.z + sh.v.w


# ---------------------------------------------------------------------------
# Helpers for MaterialX shader generation & override loading
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def generated_override_dir(tmp_path_factory) -> Path:
    """Generate both genglsl and genosl override libraries into a temp dir."""
    out_dir = tmp_path_factory.mktemp("mtlx_stdlib_color_comp")
    for ctx_cls in (GlslGeneratorContext, OslGeneratorContext):
        for mod_name, gen_fn in (("color", color.generate),
                                 ("compositing", compositing.generate)):
            with ctx_cls(
                f"metashade_stdlib_{mod_name}", out_dir, impl_only=True
            ) as ctx:
                gen_fn(ctx)
    return out_dir


def _load_doc(override_dir: Path | None, target: str):
    """Load stock MaterialX stdlib, optionally preceded by Metashade overrides."""
    doc = mx.createDocument()
    search_path = mx.getDefaultDataSearchPath()

    if override_dir is not None:
        search_path.prepend(mx.FilePath(str(override_dir)))
        for mod_name in ("color", "compositing"):
            impl_file = (
                override_dir / f"metashade_stdlib_{mod_name}_{target}_impl.mtlx"
            )
            mx.readFromXmlFile(doc, str(impl_file))

    mx.loadLibraries(mx.getDefaultDataLibraryFolders(), search_path, doc)
    return doc, search_path


def _parse_nodedef(nodedef_name: str) -> tuple[str, str]:
    """Split ``ND_<category>_<type>`` into ``(category, mtlx_type)``."""
    stem = nodedef_name.removeprefix("ND_")
    category, mtlx_type = stem.rsplit("_", 1)
    return category, mtlx_type


def _add_uv_inputs(ng: mx.NodeGraph):
    """Add ``texcoord`` and ``separate2`` nodes returning ``(sep_name)``."""
    tc = ng.addNode("texcoord", "uv", "vector2")
    sep = ng.addNode("separate2", "uv_sep", "multioutput")
    sep.setConnectedNode("in", tc)
    return sep


def _make_uv_value(
    ng: mx.NodeGraph,
    sep: mx.Node,
    prefix: str,
    mtlx_type: str,
    variant: int = 0,
) -> mx.Node:
    """Create a spatially varying UV-driven value of *mtlx_type*."""
    # Derive 4 distinct smooth ramps from u and v so inputs vary across the
    # entire 2D domain and hit edge cases cleanly.
    if mtlx_type == "float":
        if variant == 0:
            n = ng.addNode("multiply", f"{prefix}_val", "float")
            i1 = n.addInput("in1", "float")
            i1.setNodeName(sep.getName())
            i1.setOutputString("outx")
            n.setInputValue("in2", 1.0, "float")
            return n
        n = ng.addNode("multiply", f"{prefix}_val", "float")
        i1 = n.addInput("in1", "float")
        i1.setNodeName(sep.getName())
        i1.setOutputString("outy")
        n.setInputValue("in2", 1.0, "float")
        return n

    if mtlx_type == "vector2":
        c = ng.addNode("combine2", f"{prefix}_val", "vector2")
        i1 = c.addInput("in1", "float")
        i1.setNodeName(sep.getName())
        i1.setOutputString("outx" if variant == 0 else "outy")
        i2 = c.addInput("in2", "float")
        i2.setNodeName(sep.getName())
        i2.setOutputString("outy" if variant == 0 else "outx")
        return c

    if mtlx_type in ("color3", "vector3"):
        c = ng.addNode("combine3", f"{prefix}_val", mtlx_type)
        i1 = c.addInput("in1", "float")
        i1.setNodeName(sep.getName())
        i1.setOutputString("outx" if variant == 0 else "outy")
        i2 = c.addInput("in2", "float")
        i2.setNodeName(sep.getName())
        i2.setOutputString("outy" if variant == 0 else "outx")
        c.setInputValue("in3", 0.35 if variant == 0 else 0.72, "float")
        return c

    if mtlx_type in ("color4", "vector4"):
        # Compute alpha = 0.2 + 0.8 * v (or u for variant 1) so alpha is
        # non-zero for unpremult and spans summedAlpha <= 1 and > 1 for
        # disjointover.
        mul_a = ng.addNode("multiply", f"{prefix}_amul", "float")
        ia = mul_a.addInput("in1", "float")
        ia.setNodeName(sep.getName())
        ia.setOutputString("outy" if variant == 0 else "outx")
        mul_a.setInputValue("in2", 0.8, "float")

        add_a = ng.addNode("add", f"{prefix}_a", "float")
        add_a.setConnectedNode("in1", mul_a)
        add_a.setInputValue("in2", 0.2, "float")

        c = ng.addNode("combine4", f"{prefix}_val", mtlx_type)
        i1 = c.addInput("in1", "float")
        i1.setNodeName(sep.getName())
        i1.setOutputString("outx" if variant == 0 else "outy")
        i2 = c.addInput("in2", "float")
        i2.setNodeName(sep.getName())
        i2.setOutputString("outy" if variant == 0 else "outx")
        c.setInputValue("in3", 0.35 if variant == 0 else 0.65, "float")
        c.setConnectedNode("in4", add_a)
        return c

    raise ValueError(f"Unsupported type: {mtlx_type}")


def _build_node_test_graph(doc: mx.Document, nodedef_name: str) -> mx.Output:
    """Build a MaterialX NodeGraph exercising *nodedef_name* with UV inputs."""
    category, mtlx_type = _parse_nodedef(nodedef_name)
    ng = doc.addNodeGraph(f"NG_test_{category}_{mtlx_type}")
    sep = _add_uv_inputs(ng)

    node = ng.addNode(category, "target_node", mtlx_type)

    if category == "luminance":
        in_node = _make_uv_value(ng, sep, "in", mtlx_type, variant=0)
        node.setConnectedNode("in", in_node)
        coeffs = (
            mx.Color3(0.2126, 0.7152, 0.0722)
            if mtlx_type == "color3"
            else mx.Color3(0.2722287, 0.6740818, 0.0536895)
        )
        node.setInputValue("lumacoeffs", coeffs, "color3")

    elif category in ("rgbtohsv", "hsvtorgb", "premult", "unpremult"):
        in_node = _make_uv_value(ng, sep, "in", mtlx_type, variant=0)
        node.setConnectedNode("in", in_node)

    elif category == "smoothstep":
        in_node = _make_uv_value(ng, sep, "in", mtlx_type, variant=0)
        node.setConnectedNode("in", in_node)
        low_vals = {
            "float": 0.2,
            "vector2": mx.Vector2(0.15, 0.25),
            "vector3": mx.Vector3(0.15, 0.25, 0.1),
            "vector4": mx.Vector4(0.15, 0.25, 0.1, 0.3),
            "color3": mx.Color3(0.15, 0.25, 0.1),
            "color4": mx.Color4(0.15, 0.25, 0.1, 0.3),
        }
        high_vals = {
            "float": 0.8,
            "vector2": mx.Vector2(0.85, 0.75),
            "vector3": mx.Vector3(0.85, 0.75, 0.9),
            "vector4": mx.Vector4(0.85, 0.75, 0.9, 0.95),
            "color3": mx.Color3(0.85, 0.75, 0.9),
            "color4": mx.Color4(0.85, 0.75, 0.9, 0.95),
        }
        node.setInputValue("low", low_vals[mtlx_type], mtlx_type)
        node.setInputValue("high", high_vals[mtlx_type], mtlx_type)

    elif category in ("burn", "dodge", "disjointover"):
        fg_node = _make_uv_value(ng, sep, "fg", mtlx_type, variant=0)
        bg_node = _make_uv_value(ng, sep, "bg", mtlx_type, variant=1)
        node.setConnectedNode("fg", fg_node)
        node.setConnectedNode("bg", bg_node)
        node.setInputValue("mix", 0.8, "float")

    else:
        raise ValueError(f"Unhandled category: {category}")

    out = ng.addOutput("out", mtlx_type)
    out.setConnectedNode(node)
    return out


def _compile_glsl_frag(source: str) -> None:
    """Compile a GLSL fragment shader via ``glslangValidator`` if available."""
    validator = shutil.which("glslangValidator")
    if validator is None:
        pytest.skip("glslangValidator not found on PATH")
    proc = subprocess.run(
        [validator, "--stdin", "-S", "frag"],
        input=source,
        text=True,
        capture_output=True,
    )
    assert proc.returncode == 0, (
        f"glslangValidator failed:\nSTDOUT:\n{proc.stdout}\n"
        f"STDERR:\n{proc.stderr}\n"
    )


# ---------------------------------------------------------------------------
# 3. Exhaustive GlslShaderGenerator + glslangValidator verification
# ---------------------------------------------------------------------------

class TestGlslCodegenAndCompile:
    @pytest.mark.parametrize("nodedef_name", ALL_NODEDEFS)
    def test_override_wins_and_compiles(
        self, generated_override_dir, nodedef_name
    ):
        mx_gen_shader = pytest.importorskip("MaterialX.PyMaterialXGenShader")
        mx_gen_glsl = pytest.importorskip("MaterialX.PyMaterialXGenGlsl")

        doc, search_path = _load_doc(generated_override_dir, "genglsl")
        category, mtlx_type = _parse_nodedef(nodedef_name)
        expected_func = f"mx_metashade_{category}_{mtlx_type}"
        expected_impl = f"IM_metashade_{category}_{mtlx_type}_genglsl"

        nodedef = doc.getNodeDef(nodedef_name)
        assert nodedef is not None, f"Missing nodedef {nodedef_name}"
        impl = nodedef.getImplementation("genglsl")
        assert impl is not None, f"Missing genglsl impl for {nodedef_name}"
        assert impl.getName() == expected_impl, (
            f"Expected override {expected_impl} to win, got {impl.getName()}"
        )

        out = _build_node_test_graph(doc, nodedef_name)
        gen = mx_gen_glsl.GlslShaderGenerator.create()
        ctx = mx_gen_shader.GenContext(gen)
        ctx.registerSourceCodeSearchPath(search_path)
        shader = gen.generate(f"shader_{category}_{mtlx_type}", out, ctx)
        frag_src = shader.getSourceCode("pixel")

        assert f"void {expected_func}(" in frag_src
        assert f"{expected_func}(" in frag_src
        _compile_glsl_frag(frag_src)

    def test_multi_node_combined_graph_compiles(self, generated_override_dir):
        """Chaining multiple overridden nodes deduplicates shared source files."""
        mx_gen_shader = pytest.importorskip("MaterialX.PyMaterialXGenShader")
        mx_gen_glsl = pytest.importorskip("MaterialX.PyMaterialXGenGlsl")

        doc, search_path = _load_doc(generated_override_dir, "genglsl")
        ng = doc.addNodeGraph("NG_combined")
        sep = _add_uv_inputs(ng)

        c4_a = _make_uv_value(ng, sep, "a", "color4", variant=0)
        c4_b = _make_uv_value(ng, sep, "b", "color4", variant=1)

        hsv = ng.addNode("rgbtohsv", "n_hsv", "color4")
        hsv.setConnectedNode("in", c4_a)
        rgb = ng.addNode("hsvtorgb", "n_rgb", "color4")
        rgb.setConnectedNode("in", hsv)
        lum = ng.addNode("luminance", "n_lum", "color4")
        lum.setConnectedNode("in", rgb)
        ss = ng.addNode("smoothstep", "n_ss", "color4")
        ss.setConnectedNode("in", lum)
        pm = ng.addNode("premult", "n_pm", "color4")
        pm.setConnectedNode("in", ss)
        upm = ng.addNode("unpremult", "n_upm", "color4")
        upm.setConnectedNode("in", pm)
        brn = ng.addNode("burn", "n_burn", "color4")
        brn.setConnectedNode("fg", upm)
        brn.setConnectedNode("bg", c4_b)
        ddg = ng.addNode("dodge", "n_dodge", "color4")
        ddg.setConnectedNode("fg", brn)
        ddg.setConnectedNode("bg", c4_b)
        dj = ng.addNode("disjointover", "n_dj", "color4")
        dj.setConnectedNode("fg", ddg)
        dj.setConnectedNode("bg", c4_a)

        out = ng.addOutput("out", "color4")
        out.setConnectedNode(dj)

        gen = mx_gen_glsl.GlslShaderGenerator.create()
        ctx = mx_gen_shader.GenContext(gen)
        ctx.registerSourceCodeSearchPath(search_path)
        shader = gen.generate("shader_combined", out, ctx)
        frag_src = shader.getSourceCode("pixel")

        for fn in (
            "mx_metashade_rgbtohsv_color4",
            "mx_metashade_hsvtorgb_color4",
            "mx_metashade_luminance_color4",
            "mx_metashade_smoothstep_color4",
            "mx_metashade_premult_color4",
            "mx_metashade_unpremult_color4",
            "mx_metashade_burn_color4",
            "mx_metashade_dodge_color4",
            "mx_metashade_disjointover_color4",
        ):
            assert f"void {fn}(" in frag_src
        _compile_glsl_frag(frag_src)


# ---------------------------------------------------------------------------
# 4. Exhaustive OslShaderGenerator verification
# ---------------------------------------------------------------------------

def _assert_valid_osl_syntax(osl_src: str, expected_func: str) -> None:
    """Validate structural OSL syntax and absence of GLSL type leaks."""
    assert f"void {expected_func}(" in osl_src
    assert re.search(rf"\b{re.escape(expected_func)}\(", osl_src)
    assert "shader " in osl_src
    assert "output " in osl_src
    assert osl_src.count("{") == osl_src.count("}")
    assert osl_src.count("(") == osl_src.count(")")
    # Ensure no GLSL vector types leaked into OSL codegen.
    assert not re.search(r"\bvec[234]\b", osl_src)


class TestOslCodegen:
    @pytest.mark.parametrize("nodedef_name", ALL_NODEDEFS)
    def test_override_wins_and_generates_osl(
        self, generated_override_dir, nodedef_name
    ):
        mx_gen_shader = pytest.importorskip("MaterialX.PyMaterialXGenShader")
        mx_gen_osl = pytest.importorskip("MaterialX.PyMaterialXGenOsl")

        doc, search_path = _load_doc(generated_override_dir, "genosl")
        category, mtlx_type = _parse_nodedef(nodedef_name)
        expected_func = f"mx_metashade_{category}_{mtlx_type}"
        expected_impl = f"IM_metashade_{category}_{mtlx_type}_genosl"

        nodedef = doc.getNodeDef(nodedef_name)
        assert nodedef is not None, f"Missing nodedef {nodedef_name}"
        impl = nodedef.getImplementation("genosl")
        assert impl is not None, f"Missing genosl impl for {nodedef_name}"
        assert impl.getName() == expected_impl, (
            f"Expected override {expected_impl} to win, got {impl.getName()}"
        )

        out = _build_node_test_graph(doc, nodedef_name)
        gen = mx_gen_osl.OslShaderGenerator.create()
        ctx = mx_gen_shader.GenContext(gen)
        ctx.registerSourceCodeSearchPath(search_path)
        shader = gen.generate(f"osl_{category}_{mtlx_type}", out, ctx)
        osl_src = shader.getSourceCode("pixel")

        _assert_valid_osl_syntax(osl_src, expected_func)


# ---------------------------------------------------------------------------
# 5. LLVMpipe GLSL render verification (pixel-diff vs stock MaterialX)
# ---------------------------------------------------------------------------

def _render_graph_pixels(
    doc: mx.Document,
    search_path: mx.FileSearchPath,
    out: mx.Output,
    shader_name: str,
    width: int = 32,
    height: int = 32,
) -> list[tuple[float, float, float, float]]:
    import MaterialX.PyMaterialXGenGlsl as mx_gen_glsl
    import MaterialX.PyMaterialXGenShader as mx_gen_shader
    import MaterialX.PyMaterialXRender as mx_render
    import MaterialX.PyMaterialXRenderGlsl as mx_render_glsl

    gen = mx_gen_glsl.GlslShaderGenerator.create()
    ctx = mx_gen_shader.GenContext(gen)
    ctx.registerSourceCodeSearchPath(search_path)
    shader = gen.generate(shader_name, out, ctx)

    renderer = mx_render_glsl.GlslRenderer.create(
        width, height, mx_render.BaseType.FLOAT
    )
    renderer.initialize()
    renderer.setImageHandler(
        mx_render_glsl.GLTextureHandler.create(
            mx_render.StbImageLoader.create()
        )
    )
    renderer.createProgram(shader)
    renderer.validateInputs()
    renderer.renderTextureSpace(mx.Vector2(0.0, 0.0), mx.Vector2(1.0, 1.0))
    img = renderer.captureImage(None)

    pixels = []
    for y in range(height):
        for x in range(width):
            c = img.getTexelColor(x, y)
            pixels.append((c[0], c[1], c[2], c[3]))
    return pixels


@pytest.mark.skipif(
    not os.environ.get("DISPLAY"),
    reason="DISPLAY not set (run under xvfb-run for LLVMpipe render tests)",
)
class TestGlslRenderParity:
    @pytest.mark.parametrize("nodedef_name", ALL_NODEDEFS)
    def test_render_pixel_diff_vs_stock(
        self, generated_override_dir, nodedef_name
    ):
        pytest.importorskip("MaterialX.PyMaterialXRenderGlsl")
        category, mtlx_type = _parse_nodedef(nodedef_name)

        stock_doc, stock_sp = _load_doc(None, "genglsl")
        stock_out = _build_node_test_graph(stock_doc, nodedef_name)
        stock_px = _render_graph_pixels(
            stock_doc, stock_sp, stock_out, f"stock_{category}_{mtlx_type}"
        )

        ms_doc, ms_sp = _load_doc(generated_override_dir, "genglsl")
        ms_out = _build_node_test_graph(ms_doc, nodedef_name)
        ms_px = _render_graph_pixels(
            ms_doc, ms_sp, ms_out, f"ms_{category}_{mtlx_type}"
        )

        assert len(stock_px) == len(ms_px)
        diffs = [
            abs(a - b)
            for p_s, p_m in zip(stock_px, ms_px)
            for a, b in zip(p_s, p_m)
        ]
        max_diff = max(diffs)
        mean_diff = sum(diffs) / len(diffs)
        assert max_diff < 1e-5, (
            f"{nodedef_name}: max_diff={max_diff:.3e}, mean_diff={mean_diff:.3e}"
        )

    def test_edge_cases_render(self, generated_override_dir):
        """Verify div-by-zero guards, degenerate smoothstep, and gray HSV."""
        pytest.importorskip("MaterialX.PyMaterialXRenderGlsl")
        import math

        def _render_const_node(category, mtlx_type, inputs):
            doc, sp = _load_doc(generated_override_dir, "genglsl")
            ng = doc.addNodeGraph(f"NG_edge_{category}")
            node = ng.addNode(category, "n", mtlx_type)
            for name, (val, t) in inputs.items():
                node.setInputValue(name, val, t)
            out = ng.addOutput("out", mtlx_type)
            out.setConnectedNode(node)
            px = _render_graph_pixels(
                doc, sp, out, f"edge_{category}", width=4, height=4
            )
            c = px[0]
            assert all(math.isfinite(ch) for ch in c), f"{category}: non-finite {c}"
            return c

        # burn with fg == 0 -> guarded to 0.0
        c = _render_const_node("burn", "float", {
            "fg": (0.0, "float"), "bg": (0.5, "float"), "mix": (1.0, "float"),
        })
        assert c[0] == pytest.approx(0.0, abs=1e-6)

        # dodge with fg == 1 -> guarded to 0.0
        c = _render_const_node("dodge", "float", {
            "fg": (1.0, "float"), "bg": (0.5, "float"), "mix": (1.0, "float"),
        })
        assert c[0] == pytest.approx(0.0, abs=1e-6)

        # unpremult with alpha == 0 -> passed through unchanged (no NaN/inf)
        c = _render_const_node("unpremult", "color4", {
            "in": (mx.Color4(0.25, 0.5, 0.75, 0.0), "color4"),
        })
        assert c == pytest.approx((0.25, 0.5, 0.75, 0.0), abs=1e-6)

        # disjointover with summedAlpha > 1 and bg.a == 0 -> guarded RGB = 0
        c = _render_const_node("disjointover", "color4", {
            "fg": (mx.Color4(0.2, 0.4, 0.6, 1.5), "color4"),
            "bg": (mx.Color4(0.1, 0.2, 0.3, 0.0), "color4"),
            "mix": (1.0, "float"),
        })
        assert c == pytest.approx((0.0, 0.0, 0.0, 1.0), abs=1e-6)

        # smoothstep with low == high == 0.5 -> val >= high gives 1.0
        c = _render_const_node("smoothstep", "float", {
            "in": (0.5, "float"), "low": (0.5, "float"), "high": (0.5, "float"),
        })
        assert c[0] == pytest.approx(1.0, abs=1e-6)

        # rgbtohsv with achromatic gray -> h=0, s=0, v=0.5, alpha preserved
        c = _render_const_node("rgbtohsv", "color4", {
            "in": (mx.Color4(0.5, 0.5, 0.5, 0.75), "color4"),
        })
        assert c == pytest.approx((0.0, 0.0, 0.5, 0.75), abs=1e-6)

        # hsvtorgb with s == 0 -> (v, v, v), alpha preserved
        c = _render_const_node("hsvtorgb", "color4", {
            "in": (mx.Color4(0.33, 0.0, 0.6, 0.4), "color4"),
        })
        assert c == pytest.approx((0.6, 0.6, 0.6, 0.4), abs=1e-6)

