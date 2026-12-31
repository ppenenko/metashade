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
            assert isinstance(result, dtype._get_dtype())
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
    """lerp must return the type of the interpolated values, not the weight."""

    def _lerp(self, sh, dtype):
        with sh.function('f')(t = sh.Float, a = dtype, b = dtype):
            result = sh.t.lerp(sh.a, sh.b)
            assert isinstance(result, dtype._get_dtype())
            return str(result)

    @ctx_cls_hgo
    def test_scalar_lerp_scalar(self, ctx_cls):
        """float.lerp(float, float) returns float."""
        with ctx_cls(no_file=True) as sh:
            self._lerp(sh, sh.Float)

    @ctx_cls_hgo
    def test_scalar_lerp_vec3(self, ctx_cls):
        """float.lerp(Float3, Float3) returns Float3, not Float."""
        with ctx_cls(no_file=True) as sh:
            self._lerp(sh, sh.Float3)

    @ctx_cls_hg
    def test_scalar_lerp_vec4(self, ctx_cls):
        """float.lerp(Float4, Float4) returns Float4."""
        with ctx_cls(no_file=True) as sh:
            self._lerp(sh, sh.Float4)

    @ctx_cls_hgo
    def test_lerp_expression_string(self, ctx_cls):
        """lerp emits the correct intrinsic call."""
        with ctx_cls(no_file=True) as sh:
            result_str = self._lerp(sh, sh.Float3)
            if isinstance(ctx_cls(), HlslTestContext):
                assert result_str == 'lerp(a, b, t)'
            else:
                assert result_str == 'mix(a, b, t)'


class TestIntIntrinsics:
    """Integer scalar and vector types must not expose float-only intrinsics."""

    _FLOAT_ONLY_INTRINSICS = (
        'sin', 'cos', 'acos', 'saturate', 'lerp',
        'sqrt', 'pow', 'floor', 'ceil', 'ddx', 'ddy', 'clip'
    )

    @ctx_cls_hgo
    def test_int_scalar_no_float_intrinsics(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(v = sh.Int):
                for name in self._FLOAT_ONLY_INTRINSICS:
                    with pytest.raises(AttributeError):
                        getattr(sh.v, name)

                literal = sh.Int(1)
                with pytest.raises(AttributeError):
                    literal.sin()
                with pytest.raises(AttributeError):
                    literal.saturate()

    @ctx_cls_hg
    def test_int_vector_no_float_intrinsics(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            vec_types = [sh.Int2, sh.Int3, sh.Int4]
            if issubclass(ctx_cls, HlslTestContext):
                vec_types.insert(0, sh.Int1)

            for vec_type in vec_types:
                name_suffix = vec_type._get_dtype().__name__
                with sh.function(f'f_{name_suffix}')(v = vec_type):
                    for name in self._FLOAT_ONLY_INTRINSICS:
                        with pytest.raises(AttributeError):
                            getattr(sh.v, name)

            v3 = sh.Int3((1, 2, 3))
            with pytest.raises(AttributeError):
                v3.acos()
            with pytest.raises(AttributeError):
                v3.saturate()

    def test_hlsl_int_retains_numeric_intrinsics(self):
        with HlslTestContext(no_file=True) as sh:
            with sh.function('f_int')(a = sh.Int, b = sh.Int, c = sh.Int):
                res_abs = sh.a.abs()
                assert isinstance(res_abs, sh.Int._get_dtype())
                assert str(res_abs) == 'abs(a)'

                res_min = sh.a.min(sh.b)
                assert isinstance(res_min, sh.Int._get_dtype())
                assert str(res_min) == 'min(a, b)'

                res_max = sh.a.max(sh.b)
                assert isinstance(res_max, sh.Int._get_dtype())
                assert str(res_max) == 'max(a, b)'

                res_clamp = sh.a.clamp(sh.b, sh.c)
                assert isinstance(res_clamp, sh.Int._get_dtype())
                assert str(res_clamp) == 'clamp(a, b, c)'

            with sh.function('f_int3')(a = sh.Int3, b = sh.Int3, c = sh.Int3):
                res_abs = sh.a.abs()
                assert isinstance(res_abs, sh.Int3._get_dtype())
                assert str(res_abs) == 'abs(a)'

                res_min = sh.a.min(sh.b)
                assert isinstance(res_min, sh.Int3._get_dtype())
                assert str(res_min) == 'min(a, b)'

                res_max = sh.a.max(sh.b)
                assert isinstance(res_max, sh.Int3._get_dtype())
                assert str(res_max) == 'max(a, b)'

                res_clamp = sh.a.clamp(sh.b, sh.c)
                assert isinstance(res_clamp, sh.Int3._get_dtype())
                assert str(res_clamp) == 'clamp(a, b, c)'

    def test_hlsl_float_retains_float_and_numeric_intrinsics(self):
        with HlslTestContext(no_file=True) as sh:
            with sh.function('f_float')(
                x = sh.Float, v = sh.Float3, m = sh.Float3x3
            ):
                assert str(sh.x.sin()) == 'sin(x)'
                assert str(sh.x.abs()) == 'abs(x)'
                assert str(sh.x.ddx()) == 'ddx(x)'
                assert str(sh.v.saturate()) == 'saturate(v)'
                assert str(sh.v.clamp(0.0, 1.0)) == 'clamp(v, 0.0, 1.0)'
                assert str(sh.m.sin()) == 'sin(m)'
                assert str(sh.m.abs()) == 'abs(m)'
