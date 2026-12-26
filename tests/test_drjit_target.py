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

"""Tests for the experimental Metashade -> Dr.Jit tracing target."""

import io
import math

import pytest

dr = pytest.importorskip('drjit')

from metashade.modules import export  # noqa: E402
from metashade.std.procedural import noisy_squares  # noqa: E402
from metashade.std.surf.pbr import diffuse, fresnel, microfacet  # noqa: E402
from metashade.targets import drjit as ms_drjit  # noqa: E402
from metashade.targets.glsl import frag as glsl_frag  # noqa: E402
from metashade.targets.hlsl.sm6 import ps_6_0 as hlsl_ps_6_0  # noqa: E402
from metashade.targets.osl import generator as osl_generator  # noqa: E402


# ---------------------------------------------------------------------------
# Sample Metashade shader functions (portable across GLSL, HLSL, OSL, Dr.Jit)
# ---------------------------------------------------------------------------

@export
def add_two(sh, a: 'Float', b: 'Float') -> 'Float':
    """Add two floating-point numbers."""
    sh.return_(a + b)


@export
def affine_wave(
    sh,
    x: 'Float',
    gain: 'Float' = 2.0,
    bias: 'Float' = 0.5,
) -> 'Float':
    """Compute clamp(sin(x) * gain + bias, 0.0, 1.0)."""
    sh.y = x.sin() * gain + bias
    sh.return_(sh.y.saturate())


@export
def piecewise_scale(sh, x: 'Float', threshold: 'Float') -> 'Float':
    """Predicated if/else branching test."""
    sh.out = x
    with sh.if_(x > threshold):
        sh.out = x * 2.0 + 1.0
    with sh.else_():
        sh.out = x * 0.5 - 1.0
    sh.return_(sh.out)


@export
def early_return_abs(sh, x: 'Float') -> 'Float':
    """Predicated early return test."""
    with sh.if_(x < 0.0):
        sh.return_(-x)
    sh.return_(x)


@export
def add_and_scale_out(
    sh,
    a: 'Float',
    b: 'Float',
    out_sum: 'Out[Float]',
    inout_acc: 'InOut[Float]',
) -> 'None':
    """Test Out and InOut parameter mutation."""
    out_sum._ = a + b
    inout_acc += out_sum


@export
def uv_add_tint(
    sh,
    texcoord: 'Float2',
    tint: 'Float' = 0.25,
) -> 'RgbF':
    """Simple procedural UV texture: RgbF((u + tint, v + tint, (u + v) * 0.5))."""
    sh.u = texcoord.x + tint
    sh.v = texcoord.y + tint
    sh.w = (texcoord.x + texcoord.y) * 0.5
    sh.return_(sh.RgbF((sh.u.saturate(), sh.v.saturate(), sh.w.saturate())))


def _to_list(val):
    raw = ms_drjit.unwrap(val)
    if isinstance(raw, (float, int, bool)):
        return [raw]
    return [float(x) for x in raw]


# ---------------------------------------------------------------------------
# Core Dr.Jit execution tests (scalar + LLVM JIT + AD + IR inspection)
# ---------------------------------------------------------------------------

class TestDrJitBasic:
    def test_add_two_scalar(self):
        sh = ms_drjit.Generator(backend=dr.scalar)
        sh.instantiate(add_two)

        res = sh.add_two(a=1.5, b=2.75)
        assert isinstance(res, ms_drjit.dtypes.Float)
        assert res.value == pytest.approx(4.25)

    def test_add_two_llvm_vectorized(self):
        sh = ms_drjit.Generator(backend=dr.llvm)
        sh.instantiate(add_two)

        a = dr.llvm.Float([1.0, 2.0, 3.0, -4.5])
        b = dr.llvm.Float([10.0, 20.0, 30.0, 4.5])
        res = sh.add_two(a=a, b=b)

        assert isinstance(res.value, dr.llvm.Float)
        assert _to_list(res) == pytest.approx([11.0, 22.0, 33.0, 0.0])

    def test_inline_function_context_manager(self):
        sh = ms_drjit.Generator(backend='llvm')
        with sh.function('inline_add', sh.Float)(
            a=sh.Float([1.0, 2.0]),
            b=sh.Float([3.0, 4.0]),
        ) as fn:
            sh.tmp = sh.a + sh.b
            sh.return_(sh.tmp * 2.0)

        assert _to_list(fn.result) == pytest.approx([8.0, 12.0])

    def test_default_arguments_and_intrinsics(self):
        sh = ms_drjit.Generator(backend=dr.llvm)
        sh.instantiate(affine_wave)

        xs = [0.0, math.pi / 2.0, -math.pi / 2.0]
        res = sh.affine_wave(x=dr.llvm.Float(xs))
        expected = [
            max(0.0, min(1.0, math.sin(x) * 2.0 + 0.5)) for x in xs
        ]
        assert _to_list(res) == pytest.approx(expected, abs=1e-6)

    def test_drjit_lazy_ir_graphviz_and_eval(self):
        sh = ms_drjit.Generator(backend=dr.llvm)
        sh.instantiate(add_two)
        sh.instantiate(affine_wave)

        a = dr.llvm.Float([0.2, 0.4, 0.6])
        b = dr.llvm.Float([0.1, 0.2, 0.3])
        dr.eval(a, b)

        # Trace without evaluating yet: result should exist in Dr.Jit's pending
        # LLVM IR graph!
        traced = sh.affine_wave(x=sh.add_two(a=a, b=b))
        dot = dr.graphviz(as_string=True)
        assert 'digraph' in dot
        assert 'LLVM f32' in dot

        dr.eval(traced.value)
        expected = [
            max(0.0, min(1.0, math.sin(x + y) * 2.0 + 0.5))
            for x, y in zip([0.2, 0.4, 0.6], [0.1, 0.2, 0.3])
        ]
        assert _to_list(traced) == pytest.approx(expected, abs=1e-6)

    def test_autodiff_llvm_ad(self):
        sh = ms_drjit.Generator(backend='llvm_ad')
        sh.instantiate(add_two)

        x = dr.llvm.ad.Float([1.0, 2.0, 3.0])
        y = dr.llvm.ad.Float([4.0, 5.0, 6.0])
        dr.enable_grad(x, y)

        # f(x, y) = (x + y) * x = x^2 + x*y  => df/dx = 2x + y, df/dy = x
        s = sh.add_two(a=x, b=y)
        out = s * sh.Float(x)
        loss = dr.sum(out.value)
        dr.backward(loss)

        assert _to_list(dr.grad(x)) == pytest.approx([6.0, 9.0, 12.0])
        assert _to_list(dr.grad(y)) == pytest.approx([1.0, 2.0, 3.0])

    def test_swizzling_and_write_masks(self):
        sh = ms_drjit.Generator(backend=dr.llvm)

        def swizzle_test(sh, v: 'Float3') -> 'Float4':
            sh.local = v
            sh.local.xy = sh.Float2((sh.local.y, sh.local.x))
            sh.return_(sh.Float4(xyz=sh.local, w=sh.Float(1.0)))

        sh.instantiate(swizzle_test)
        res = sh.swizzle_test(v=dr.llvm.Array3f([1.0, 2.0], [3.0, 4.0], [5.0, 6.0]))
        assert _to_list(res.x) == pytest.approx([3.0, 4.0])
        assert _to_list(res.y) == pytest.approx([1.0, 2.0])
        assert _to_list(res.z) == pytest.approx([5.0, 6.0])
        # Literal w=1.0 stays scalar-broadcast (width 1) in Dr.Jit until expanded
        assert _to_list(res.w) == pytest.approx([1.0])

    def test_out_and_inout_params(self):
        sh = ms_drjit.Generator(backend=dr.llvm)
        sh.instantiate(add_and_scale_out)

        def driver(sh, a: 'Float', b: 'Float') -> 'Float':
            sh.s = sh.Float(0.0)
            sh.acc = sh.Float(10.0)
            sh.add_and_scale_out(a=a, b=b, out_sum=sh.s, inout_acc=sh.acc)
            sh.return_(sh.acc + sh.s)

        sh.instantiate(driver)
        res = sh.driver(a=dr.llvm.Float([1.0, 2.0]), b=dr.llvm.Float([3.0, 5.0]))
        # s = [4, 7], acc = 10 + s = [14, 17], return acc + s = [18, 24]
        assert _to_list(res) == pytest.approx([18.0, 24.0])


# ---------------------------------------------------------------------------
# Predicated control flow (if_ / else_ / conditional return_)
# ---------------------------------------------------------------------------

class TestDrJitControlFlow:
    def test_predicated_if_else_vectorized(self):
        sh = ms_drjit.Generator(backend=dr.llvm)
        sh.instantiate(piecewise_scale)

        xs = dr.llvm.Float([-2.0, 0.0, 1.0, 3.0])
        res = sh.piecewise_scale(x=xs, threshold=0.5)
        # <= 0.5: x * 0.5 - 1.0 => [-2.0, -1.0]
        # >  0.5: x * 2.0 + 1.0 => [3.0, 7.0]
        assert _to_list(res) == pytest.approx([-2.0, -1.0, 3.0, 7.0])

    def test_predicated_early_return_vectorized(self):
        sh = ms_drjit.Generator(backend=dr.llvm)
        sh.instantiate(early_return_abs)

        xs = dr.llvm.Float([-3.5, 0.0, 2.25, -0.5])
        res = sh.early_return_abs(x=xs)
        assert _to_list(res) == pytest.approx([3.5, 0.0, 2.25, 0.5])

    def test_for_loop_raises_clear_not_implemented(self):
        sh = ms_drjit.Generator(backend=dr.llvm)

        def loop_fn(sh, n: 'Int') -> 'Int':
            with sh.for_(i=n):
                pass
            sh.return_(n)

        sh.instantiate(loop_fn)
        with pytest.raises(NotImplementedError, match='with sh.for_'):
            sh.loop_fn(n=4)


# ---------------------------------------------------------------------------
# Cross-target parity: same Metashade source -> GLSL, HLSL, OSL AND Dr.Jit
# ---------------------------------------------------------------------------

class TestCrossTargetParity:
    def test_same_function_emits_glsl_hlsl_osl_and_runs_drjit(self):
        # 1. Generate GLSL
        glsl_buf = io.StringIO()
        sh_glsl = glsl_frag.Generator(glsl_buf, glsl_version=None)
        sh_glsl.instantiate(add_two)
        sh_glsl.instantiate(affine_wave)
        glsl_src = glsl_buf.getvalue()
        assert 'float add_two(float a, float b)' in glsl_src
        assert 'return a + b;' in glsl_src
        assert 'float affine_wave(' in glsl_src

        # 2. Generate HLSL
        hlsl_buf = io.StringIO()
        sh_hlsl = hlsl_ps_6_0.Generator(hlsl_buf)
        sh_hlsl.instantiate(add_two)
        sh_hlsl.instantiate(affine_wave)
        hlsl_src = hlsl_buf.getvalue()
        assert 'float add_two(float a, float b)' in hlsl_src
        assert 'return a + b;' in hlsl_src

        # 3. Generate OSL
        osl_buf = io.StringIO()
        sh_osl = osl_generator.Generator(osl_buf)
        sh_osl.instantiate(add_two)
        sh_osl.instantiate(affine_wave)
        osl_src = osl_buf.getvalue()
        assert 'float add_two(float a, float b)' in osl_src
        assert 'return a + b;' in osl_src

        # 4. Execute the EXACT SAME Python functions live via Dr.Jit
        sh_dr = ms_drjit.Generator(backend=dr.llvm)
        sh_dr.instantiate(add_two)
        sh_dr.instantiate(affine_wave)

        assert _to_list(
            sh_dr.add_two(a=dr.llvm.Float([1.25, -0.5]), b=dr.llvm.Float([2.75, 1.5]))
        ) == pytest.approx([4.0, 1.0])
        assert _to_list(
            sh_dr.affine_wave(x=dr.llvm.Float([0.0, math.pi / 2.0]))
        ) == pytest.approx([0.5, 1.0], abs=1e-6)


# ---------------------------------------------------------------------------
# Running unmodified metashade.std modules natively in Dr.Jit
# ---------------------------------------------------------------------------

class TestMetashadeStdOnDrJit:
    def test_std_pbr_functions(self):
        sh = ms_drjit.Generator(backend='llvm_ad')
        sh.instantiate(diffuse)
        sh.instantiate(fresnel)
        sh.instantiate(microfacet)

        # Fd_Lambert
        lambert = sh.Fd_Lambert()
        assert _to_list(lambert) == pytest.approx([1.0 / math.pi], abs=1e-6)

        # F_Schlick + analytical AD gradient w.r.t. LdotH
        ldoth = dr.llvm.ad.Float([0.0, 0.5, 1.0])
        dr.enable_grad(ldoth)
        f0 = dr.llvm.ad.Array3f(0.04, 0.04, 0.04)
        F = sh.F_Schlick(LdotH=ldoth, rgbF0=f0)
        expected_r = [0.04 + (1.0 - 0.04) * ((1.0 - x) ** 5) for x in [0.0, 0.5, 1.0]]
        assert _to_list(F.r) == pytest.approx(expected_r, abs=1e-6)

        # d/d(LdotH) [0.04 + 0.96 * (1 - x)^5] = -5 * 0.96 * (1 - x)^4
        dr.backward(dr.sum(F.r.value))
        expected_grad = [-5.0 * 0.96 * ((1.0 - x) ** 4) for x in [0.0, 0.5, 1.0]]
        assert _to_list(dr.grad(ldoth)) == pytest.approx(expected_grad, abs=1e-5)

        # D_Ggx & V_SmithGgxCorrelated
        ndoth = dr.llvm.ad.Float([0.5, 0.9])
        alpha = dr.llvm.ad.Float([0.4, 0.4])
        d_val = sh.D_Ggx(NdotH=ndoth, fAlphaRoughness=alpha)
        for idx, nh in enumerate([0.5, 0.9]):
            a2 = 0.4 * 0.4
            f = (nh * a2 - nh) * nh + 1.0
            exp_d = max(0.0, min(1.0, a2 / (math.pi * f * f)))
            assert _to_list(d_val)[idx] == pytest.approx(exp_d, abs=1e-6)

        v_val = sh.V_SmithGgxCorrelated(
            NdotV=dr.llvm.ad.Float([0.6, 0.8]),
            NdotL=dr.llvm.ad.Float([0.7, 0.9]),
            fAlphaRoughness=alpha,
        )
        for idx, (nv, nl) in enumerate([(0.6, 0.7), (0.8, 0.9)]):
            a2 = 0.4 * 0.4
            ggx_l = nv * math.sqrt((nl - nl * a2) * nl + a2)
            ggx_v = nl * math.sqrt((nv - nv * a2) * nv + a2)
            exp_v = max(0.0, min(1.0, 0.5 / (ggx_l + ggx_v)))
            assert _to_list(v_val)[idx] == pytest.approx(exp_v, abs=1e-6)

    def test_std_noisy_squares2d(self):
        # 1. Exact bit-for-bit match against direct raw Dr.Jit LLVM f32 math
        sh_llvm = ms_drjit.Generator(backend=dr.llvm)
        sh_llvm.instantiate(noisy_squares)

        uvs = [(0.15, 0.35), (0.72, 0.84)]
        uv_arr = dr.llvm.Array2f([p[0] for p in uvs], [p[1] for p in uvs])
        res = sh_llvm.noisy_squares2d(texcoord=uv_arr, scale=10.0)

        s = dr.llvm.Float(10.0)
        uv = uv_arr * s
        warp = dr.llvm.Array2f(dr.sin(uv[1] * s), dr.sin(uv[0] * s))
        uv = uv + warp / s
        seed = dr.floor(uv[0]) + dr.floor(uv[1]) * s
        ref_r = dr.sin(seed * 12.9898) * 43758.5453
        ref_g = dr.sin(seed * 78.233) * 23421.631
        ref_b = dr.sin(seed * 39.346) * 12741.371
        assert _to_list(res.r) == pytest.approx(_to_list(ref_r - dr.floor(ref_r)), abs=1e-7)
        assert _to_list(res.g) == pytest.approx(_to_list(ref_g - dr.floor(ref_g)), abs=1e-7)
        assert _to_list(res.b) == pytest.approx(_to_list(ref_b - dr.floor(ref_b)), abs=1e-7)

        # 2. Exact match on dr.scalar (f64) against Python math reference
        sh_scalar = ms_drjit.Generator(backend=dr.scalar)
        sh_scalar.instantiate(noisy_squares)
        for u0, v0 in uvs:
            res_s = sh_scalar.noisy_squares2d(texcoord=(u0, v0), scale=10.0)
            u, v = u0 * 10.0, v0 * 10.0
            u, v = u + math.sin(v * 10.0) / 10.0, v + math.sin(u * 10.0) / 10.0
            seed_s = math.floor(u) + math.floor(v) * 10.0
            r = math.sin(seed_s * 12.9898) * 43758.5453
            g = math.sin(seed_s * 78.233) * 23421.631
            b = math.sin(seed_s * 39.346) * 12741.371
            assert res_s.r.value == pytest.approx(r - math.floor(r), abs=1e-6)
            assert res_s.g.value == pytest.approx(g - math.floor(g), abs=1e-6)
            assert res_s.b.value == pytest.approx(b - math.floor(b), abs=1e-6)


# ---------------------------------------------------------------------------
# Mitsuba 3 / HdMitsuba custom mi.Texture plugin bridge tests
# ---------------------------------------------------------------------------

class TestMitsubaTextureBridge:
    def test_render_metashade_texture_in_mitsuba_and_differentiate(self):
        mi = pytest.importorskip('mitsuba')
        from metashade.targets.drjit import mitsuba as ms_mitsuba

        mi.set_variant('llvm_ad_rgb')

        ms_mitsuba.register_texture('metashade_uv_add_tint', uv_add_tint)
        ms_mitsuba.register_texture(
            'metashade_noisy_squares2d', noisy_squares.noisy_squares2d
        )

        # 1. Render a scene with our Metashade procedural `uv_add_tint` texture
        scene = mi.load_dict({
            'type': 'scene',
            'integrator': {'type': 'direct'},
            'sensor': {
                'type': 'perspective',
                'to_world': mi.ScalarTransform4f().look_at(
                    origin=[0, 0, 2], target=[0, 0, 0], up=[0, 1, 0]
                ),
                'film': {
                    'type': 'hdrfilm',
                    'width': 16,
                    'height': 16,
                    'rfilter': {'type': 'box'},
                },
                'sampler': {'type': 'independent', 'sample_count': 4},
            },
            'env': {'type': 'constant', 'radiance': {'type': 'rgb', 'value': 1.0}},
            'quad': {
                'type': 'rectangle',
                'bsdf': {
                    'type': 'diffuse',
                    'reflectance': {
                        'type': 'metashade_uv_add_tint',
                        'tint': 0.2,
                    },
                },
            },
        })

        # Verify parameter traversal & differentiable rendering backprop!
        params = mi.traverse(scene)
        assert 'quad.bsdf.reflectance.tint' in params
        dr.enable_grad(params['quad.bsdf.reflectance.tint'])
        params.update()

        img = mi.render(scene, params=params)
        assert tuple(img.shape) == (16, 16, 3)

        # Increasing tint increases R & G albedo -> positive d(mean_image)/d(tint)
        loss = dr.mean(img)
        dr.backward(loss)
        grad_tint = float(dr.grad(params['quad.bsdf.reflectance.tint'])[0])
        assert grad_tint > 0.0

        # 2. Also verify unmodified `metashade.std.procedural.noisy_squares2d`
        #    renders cleanly as a Mitsuba 3 texture plugin!
        scene_ns = mi.load_dict({
            'type': 'scene',
            'integrator': {'type': 'direct'},
            'sensor': {
                'type': 'perspective',
                'to_world': mi.ScalarTransform4f().look_at(
                    origin=[0, 0, 2], target=[0, 0, 0], up=[0, 1, 0]
                ),
                'film': {
                    'type': 'hdrfilm',
                    'width': 16,
                    'height': 16,
                    'rfilter': {'type': 'box'},
                },
                'sampler': {'type': 'independent', 'sample_count': 4},
            },
            'env': {'type': 'constant', 'radiance': {'type': 'rgb', 'value': 1.0}},
            'quad': {
                'type': 'rectangle',
                'bsdf': {
                    'type': 'diffuse',
                    'reflectance': {
                        'type': 'metashade_noisy_squares2d',
                        'scale': 8.0,
                    },
                },
            },
        })
        img_ns = mi.render(scene_ns)
        assert tuple(img_ns.shape) == (16, 16, 3)
        # Non-trivial spatially varying image
        assert float(dr.max(img_ns.array)[0]) > float(dr.min(img_ns.array)[0])
