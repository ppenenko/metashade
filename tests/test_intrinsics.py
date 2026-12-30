# Copyright 2023 Pavlo Penenko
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

import pytest
from metashade.targets.hlsl.sm6 import _auto_float_intrinsics as hlsl_auto_float
from metashade.util.testing import (
    ctx_cls_hg, ctx_cls_hgo, HlslTestContext, GlslTestContext
)
import _auto_float_intrinsics, _auto_numeric_intrinsics

class TestIntrinsics:
    def _test(self, auto_package):
        with HlslTestContext(as_lib = True) as sh:
            with sh.uniform_buffer(dx_register = 0, name = 'cb'):
                sh.uniform('g_f', sh.Float)
                for dim in range(1, 5):
                    sh.uniform(
                        f'g_f{dim}',
                        getattr(sh, f'Float{dim}')
                    )

                for row in range(1, 5):
                    for col in range(1, 5):
                        sh.uniform(
                            f'g_f{row}x{col}',
                            getattr(sh, f'Float{row}x{col}')
                        )

            auto_package.test(sh)

    def test_float_intrinsics(self):
        self._test(_auto_float_intrinsics)

    def test_numeric_intrinsics(self):
        self._test(_auto_numeric_intrinsics)

    def test_lerp_and_pow_not_auto_generated(self):
        """lerp and pow are manually implemented, not in auto intrinsics."""
        assert 'lerp' not in hlsl_auto_float.AnyLayoutMixin.__dict__
        assert 'pow' not in hlsl_auto_float.AnyLayoutMixin.__dict__


class TestFloatIntrinsics:
    """Tests for float intrinsics across HLSL, GLSL and OSL.

    Each test validates return type and expression string for scalar
    and vector types.  New intrinsics should be added as additional
    test methods following the same pattern.  Inputs are function
    parameters because OSL has no uniforms.
    """

    def _check(self, sh, dtype, intrinsic, expected_expr):
        with sh.function('f')(v = dtype):
            result = intrinsic(sh.v)
            assert type(result) is dtype._get_dtype()
            assert str(result) == expected_expr

    @ctx_cls_hgo
    def test_floor_scalar(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float, lambda v: v.floor(), 'floor(v)')

    @ctx_cls_hgo
    def test_floor_vec3(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float3, lambda v: v.floor(), 'floor(v)')

    @ctx_cls_hgo
    def test_sin_scalar(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float, lambda v: v.sin(), 'sin(v)')

    @ctx_cls_hgo
    def test_sin_vec3(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float3, lambda v: v.sin(), 'sin(v)')

    @ctx_cls_hgo
    def test_cos_scalar(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float, lambda v: v.cos(), 'cos(v)')

    @ctx_cls_hgo
    def test_cos_vec3(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float3, lambda v: v.cos(), 'cos(v)')

    @ctx_cls_hgo
    def test_radians_scalar(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float, lambda v: v.radians(), 'radians(v)')

    @ctx_cls_hgo
    def test_radians_vec3(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float3, lambda v: v.radians(), 'radians(v)')

    @ctx_cls_hgo
    def test_clamp_scalar(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(
                sh, sh.Float, lambda v: v.clamp(0.25, 0.75),
                'clamp(v, 0.25, 0.75)'
            )

    @ctx_cls_hgo
    def test_clamp_vec3(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(
                sh, sh.Float3, lambda v: v.clamp(0.25, 0.75),
                'clamp(v, 0.25, 0.75)'
            )

    @ctx_cls_hgo
    def test_pow_scalar(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float, lambda v: v.pow(v), 'pow(v, v)')

    @ctx_cls_hgo
    def test_pow_vec3(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float3, lambda v: v.pow(v), 'pow(v, v)')

    @staticmethod
    def _saturate_expr(ctx_cls):
        # GLSL and OSL have no saturate, so it's emitted as a clamp.
        if issubclass(ctx_cls, HlslTestContext):
            return 'saturate(v)'
        return 'clamp(v, 0.0, 1.0)'

    @ctx_cls_hgo
    def test_saturate_scalar(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(
                sh, sh.Float, lambda v: v.saturate(),
                self._saturate_expr(ctx_cls)
            )

    @ctx_cls_hgo
    def test_saturate_vec3(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(
                sh, sh.Float3, lambda v: v.saturate(),
                self._saturate_expr(ctx_cls)
            )

    @ctx_cls_hgo
    def test_sqrt_scalar(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float, lambda v: v.sqrt(), 'sqrt(v)')

    @ctx_cls_hgo
    def test_sqrt_vec3(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            self._check(sh, sh.Float3, lambda v: v.sqrt(), 'sqrt(v)')


class TestLerpReturnType:
    """lerp validates operand/weight types and returns the value type."""

    @staticmethod
    def _expected_call(ctx_cls, a, b, t):
        fn = 'lerp' if issubclass(ctx_cls, HlslTestContext) else 'mix'
        return f'{fn}({a}, {b}, {t})'

    def _lerp(self, sh, dtype, weight_dtype=None):
        if weight_dtype is None:
            weight_dtype = sh.Float
        with sh.function('f')(t = weight_dtype, a = dtype, b = dtype):
            result = sh.t.lerp(sh.a, sh.b)
            assert type(result) is dtype._get_dtype()
            return str(result)

    @ctx_cls_hgo
    def test_scalar_lerp_scalar(self, ctx_cls):
        """float.lerp(float, float) returns float."""
        with ctx_cls(no_file=True) as sh:
            expr = self._lerp(sh, sh.Float)
            assert expr == self._expected_call(ctx_cls, 'a', 'b', 't')

    @ctx_cls_hgo
    def test_scalar_lerp_vec3(self, ctx_cls):
        """float.lerp(Float3, Float3) returns Float3, not Float."""
        with ctx_cls(no_file=True) as sh:
            expr = self._lerp(sh, sh.Float3)
            assert expr == self._expected_call(ctx_cls, 'a', 'b', 't')

    @ctx_cls_hgo
    def test_scalar_lerp_rgb(self, ctx_cls):
        """float.lerp(RgbF, RgbF) returns RgbF."""
        with ctx_cls(no_file=True) as sh:
            expr = self._lerp(sh, sh.RgbF)
            assert expr == self._expected_call(ctx_cls, 'a', 'b', 't')

    @ctx_cls_hg
    def test_scalar_lerp_vec4(self, ctx_cls):
        """float.lerp(Float4, Float4) returns Float4."""
        with ctx_cls(no_file=True) as sh:
            expr = self._lerp(sh, sh.Float4)
            assert expr == self._expected_call(ctx_cls, 'a', 'b', 't')

    @ctx_cls_hg
    def test_scalar_lerp_rgba(self, ctx_cls):
        """float.lerp(RgbaF, RgbaF) returns RgbaF."""
        with ctx_cls(no_file=True) as sh:
            expr = self._lerp(sh, sh.RgbaF)
            assert expr == self._expected_call(ctx_cls, 'a', 'b', 't')

    @ctx_cls_hgo
    def test_vec3_lerp_vec3(self, ctx_cls):
        """Float3.lerp(Float3, Float3) returns Float3."""
        with ctx_cls(no_file=True) as sh:
            expr = self._lerp(sh, sh.Float3, weight_dtype=sh.Float3)
            assert expr == self._expected_call(ctx_cls, 'a', 'b', 't')

    @ctx_cls_hgo
    def test_rgb_lerp_rgb(self, ctx_cls):
        """RgbF.lerp(RgbF, RgbF) returns RgbF."""
        with ctx_cls(no_file=True) as sh:
            expr = self._lerp(sh, sh.RgbF, weight_dtype=sh.RgbF)
            assert expr == self._expected_call(ctx_cls, 'a', 'b', 't')

    @ctx_cls_hgo
    def test_scalar_lerp_with_literals(self, ctx_cls):
        """Python numeric literals coerce to Float in scalar lerp."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(t = sh.Float, a = sh.Float):
                r1 = sh.t.lerp(sh.a, 1.0)
                assert type(r1) is sh.Float._get_dtype()
                assert str(r1) == self._expected_call(ctx_cls, 'a', '1.0', 't')

                r2 = sh.t.lerp(0.0, sh.a)
                assert type(r2) is sh.Float._get_dtype()
                assert str(r2) == self._expected_call(ctx_cls, '0.0', 'a', 't')

                r3 = sh.t.lerp(0.0, 1.0)
                assert type(r3) is sh.Float._get_dtype()
                assert str(r3) == self._expected_call(ctx_cls, '0.0', '1.0', 't')

    @ctx_cls_hgo
    def test_lerp_expression_string(self, ctx_cls):
        """lerp emits the correct intrinsic call."""
        with ctx_cls(no_file=True) as sh:
            result_str = self._lerp(sh, sh.Float3)
            if issubclass(ctx_cls, HlslTestContext):
                assert result_str == 'lerp(a, b, t)'
            else:
                assert result_str == 'mix(a, b, t)'

    @ctx_cls_hgo
    def test_lerp_type_mismatch_hgo(self, ctx_cls):
        """Mismatched or non-float lerp operands/weights raise TypeError."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(
                t = sh.Float,
                f3 = sh.Float3,
                rgb = sh.RgbF,
                i = sh.Int,
                b = sh.Bool,
            ):
                with pytest.raises(TypeError):
                    sh.t.lerp(sh.rgb, sh.f3)
                with pytest.raises(TypeError):
                    sh.t.lerp(sh.f3, sh.rgb)
                with pytest.raises(TypeError):
                    sh.t.lerp(sh.t, sh.f3)
                with pytest.raises(TypeError):
                    sh.f3.lerp(sh.t, sh.t)
                with pytest.raises(TypeError):
                    sh.f3.lerp(sh.rgb, sh.rgb)
                with pytest.raises(TypeError):
                    sh.t.lerp(sh.i, sh.i)
                with pytest.raises(TypeError):
                    sh.t.lerp(sh.b, sh.b)
                with pytest.raises(TypeError):
                    sh.t.lerp(sh.f3, 1.0)
                with pytest.raises(TypeError):
                    sh.t.lerp(sh.t, True)
                with pytest.raises(TypeError):
                    sh.f3.lerp(0.0, 1.0)

    @ctx_cls_hg
    def test_lerp_dim_mismatch(self, ctx_cls):
        """Mismatched vector dimensions in lerp raise TypeError."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(
                t = sh.Float, f2 = sh.Float2, f3 = sh.Float3
            ):
                with pytest.raises(TypeError):
                    sh.t.lerp(sh.f3, sh.f2)
                with pytest.raises(TypeError):
                    sh.f3.lerp(sh.f2, sh.f2)

    def test_lerp_int_weight_hlsl(self):
        """Int weight in HLSL lerp raises TypeError."""
        with HlslTestContext(no_file=True) as sh:
            with sh.function('f')(i = sh.Int, a = sh.Float, b = sh.Float):
                with pytest.raises(TypeError):
                    sh.i.lerp(sh.a, sh.b)


class TestPow:
    """pow() accepts matching types or unitless scalar exponents."""

    @staticmethod
    def _expected_scalar_pow(ctx_cls, base, exp, glsl_type):
        if issubclass(ctx_cls, GlslTestContext):
            return f'pow({base}, {glsl_type}({exp}))'
        return f'pow({base}, {exp})'

    @ctx_cls_hgo
    def test_pow_scalar_literal(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(b = sh.Float):
                r1 = sh.b.pow(2.2)
                assert type(r1) is sh.Float._get_dtype()
                assert str(r1) == 'pow(b, 2.2)'

                r2 = sh.b.pow(2)
                assert type(r2) is sh.Float._get_dtype()
                assert str(r2) == 'pow(b, 2)'

    @ctx_cls_hgo
    def test_pow_rgb_matching(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(c = sh.RgbF, e = sh.RgbF):
                r = sh.c.pow(sh.e)
                assert type(r) is sh.RgbF._get_dtype()
                assert str(r) == 'pow(c, e)'

    @ctx_cls_hgo
    def test_pow_rgb_scalar(self, ctx_cls):
        """RgbF.pow(Float) is valid and splats to vec3 on GLSL."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(c = sh.RgbF, gamma = sh.Float):
                r = sh.c.pow(sh.gamma)
                assert type(r) is sh.RgbF._get_dtype()
                assert str(r) == self._expected_scalar_pow(
                    ctx_cls, 'c', 'gamma', 'vec3'
                )

                r_lit = sh.c.pow(2.2)
                assert type(r_lit) is sh.RgbF._get_dtype()
                assert str(r_lit) == self._expected_scalar_pow(
                    ctx_cls, 'c', '2.2', 'vec3'
                )

    @ctx_cls_hgo
    def test_pow_vec3_scalar(self, ctx_cls):
        """Float3.pow(Float) and Float3.pow(literal) splat on GLSL."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(v = sh.Float3, e = sh.Float):
                r = sh.v.pow(sh.e)
                assert type(r) is sh.Float3._get_dtype()
                assert str(r) == self._expected_scalar_pow(
                    ctx_cls, 'v', 'e', 'vec3'
                )

                r_lit = sh.v.pow(2.2)
                assert type(r_lit) is sh.Float3._get_dtype()
                assert str(r_lit) == self._expected_scalar_pow(
                    ctx_cls, 'v', '2.2', 'vec3'
                )

                r_int = sh.v.pow(2)
                assert type(r_int) is sh.Float3._get_dtype()
                assert str(r_int) == self._expected_scalar_pow(
                    ctx_cls, 'v', '2', 'vec3'
                )

    @ctx_cls_hg
    def test_pow_vec2_vec4_rgba_scalar(self, ctx_cls):
        """Float2/Float4/RgbaF with scalar exponent splat to vec2/vec4 on GLSL."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(
                v2 = sh.Float2, v4 = sh.Float4, rgba = sh.RgbaF, e = sh.Float
            ):
                r2 = sh.v2.pow(sh.e)
                assert type(r2) is sh.Float2._get_dtype()
                assert str(r2) == self._expected_scalar_pow(
                    ctx_cls, 'v2', 'e', 'vec2'
                )

                r4 = sh.v4.pow(2.2)
                assert type(r4) is sh.Float4._get_dtype()
                assert str(r4) == self._expected_scalar_pow(
                    ctx_cls, 'v4', '2.2', 'vec4'
                )

                r_rgba = sh.rgba.pow(sh.e)
                assert type(r_rgba) is sh.RgbaF._get_dtype()
                assert str(r_rgba) == self._expected_scalar_pow(
                    ctx_cls, 'rgba', 'e', 'vec4'
                )

    @ctx_cls_hgo
    def test_pow_type_mismatch_hgo(self, ctx_cls):
        """Incompatible pow exponents raise TypeError."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(
                s = sh.Float,
                v3 = sh.Float3,
                rgb = sh.RgbF,
                i = sh.Int,
                b = sh.Bool,
            ):
                with pytest.raises(TypeError):
                    sh.v3.pow(sh.i)
                with pytest.raises(TypeError):
                    sh.s.pow(sh.i)
                with pytest.raises(TypeError):
                    sh.v3.pow(sh.rgb)
                with pytest.raises(TypeError):
                    sh.rgb.pow(sh.v3)
                with pytest.raises(TypeError):
                    sh.s.pow(sh.v3)
                with pytest.raises(TypeError):
                    sh.s.pow(sh.b)
                with pytest.raises(TypeError):
                    sh.v3.pow(True)
                with pytest.raises(TypeError):
                    sh.s.pow(True)
                with pytest.raises(TypeError):
                    sh.v3.pow('2.2')

    @ctx_cls_hg
    def test_pow_dim_mismatch(self, ctx_cls):
        """Mismatched vector dimensions in pow raise TypeError."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(rgb = sh.RgbF, v2 = sh.Float2):
                with pytest.raises(TypeError):
                    sh.rgb.pow(sh.v2)

    def test_pow_int_base_hlsl(self):
        """Int base in HLSL pow raises TypeError."""
        with HlslTestContext(no_file=True) as sh:
            with sh.function('f')(i = sh.Int, e = sh.Float):
                with pytest.raises(TypeError):
                    sh.i.pow(sh.e)
                with pytest.raises(TypeError):
                    sh.i.pow(sh.i)

    @ctx_cls_hgo
    def test_pow_and_lerp(self, ctx_cls):
        """Compile end-to-end shader exercising pow() and lerp()."""
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('test_pow_and_lerp', sh.RgbF)(
                c0 = sh.RgbF,
                c1 = sh.RgbF,
                v0 = sh.Float3,
                v1 = sh.Float3,
                t = sh.Float,
                gamma = sh.Float,
            ):
                sh.c_pow = sh.c0.pow(sh.gamma)
                sh.c_mix = sh.t.lerp(sh.c_pow, sh.c1)
                sh.v_pow = sh.v0.pow(2.2)
                sh.v_mix = sh.v_pow.lerp(sh.v0, sh.v1)
                sh.s_mix = sh.t.lerp(sh.gamma, 1.0)
                sh.return_(sh.c_mix * (sh.s_mix + sh.v_mix.x))
