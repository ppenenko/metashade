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
Tests for reverse arithmetic operators (__radd__, __rsub__, __rmul__,
__rtruediv__) across scalar and vector shader types, including operator
precedence, parenthesization, and cross-type rejection.
"""

import pytest
from metashade.util.testing import ctx_cls_hg, ctx_cls_hgo


class TestReverseOperatorsScalar:
    """Tests for reverse operators on scalar types (Float, Int)."""

    @ctx_cls_hgo
    def test_reverse_ops_float(self, ctx_cls):
        """Test scalar OP Float across HLSL, GLSL, and OSL."""
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('test_reverse_ops_float', sh.Float)():
                sh.a = sh.Float(2.0)
                sh.r_add = 1.0 + sh.a
                sh.r_sub = 1.0 - sh.a
                sh.r_mul = 2.0 * sh.a
                sh.r_div = 1.0 / sh.a
                sh.r_int_lhs = 1 + sh.a
                sh.return_(
                    sh.r_add + sh.r_sub + sh.r_mul + sh.r_div + sh.r_int_lhs
                )

    @ctx_cls_hgo
    def test_reverse_ops_int(self, ctx_cls):
        """Test int literal OP Int across HLSL, GLSL, and OSL."""
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('test_reverse_ops_int', sh.Int)():
                sh.a = sh.Int(2)
                sh.r_add = 1 + sh.a
                sh.r_sub = 1 - sh.a
                sh.r_mul = 2 * sh.a
                sh.r_div = 10 / sh.a
                sh.return_(sh.r_add + sh.r_sub + sh.r_mul + sh.r_div)


class TestReverseOperatorsVector:
    """Tests for reverse and forward scalar-vector arithmetic operators."""

    @ctx_cls_hgo
    def test_reverse_ops_vector3(self, ctx_cls):
        """Test scalar OP 3D vectors (Float3, RgbF, Vector3f, Point3f)."""
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('test_reverse_ops_vector3', sh.RgbF)(
                s=sh.Float,
                v=sh.Float3,
                col=sh.RgbF,
                dir_v=sh.Vector3f,
                pt=sh.Point3f,
                LdotH=sh.Float,
            ):
                # Python literal OP Float3
                sh.v_add = 1.0 + sh.v
                sh.v_sub = 1.0 - sh.v
                sh.v_mul = 2.0 * sh.v
                sh.v_div = 1.0 / sh.v

                # Shader Float OP Float3
                sh.sv_add = sh.s + sh.v
                sh.sv_sub = sh.s - sh.v
                sh.sv_mul = sh.s * sh.v
                sh.sv_div = sh.s / sh.v

                # Float3 OP Python literal (forward symmetry)
                sh.vs_add = sh.v + 1.0
                sh.vs_sub = sh.v - 1.0
                sh.vs_mul = sh.v * 2.0
                sh.vs_div = sh.v / 2.0

                # Semantic 3D types (RgbF, Vector3f, Point3f)
                sh.inv_dir = 1.0 - sh.dir_v
                sh.shifted_pt = 1.0 + sh.pt
                sh.fresnel = sh.col + (1.0 - sh.col) * (1.0 - sh.LdotH).pow(5.0)
                sh.c_ops = (1.0 + sh.col) * (2.0 / sh.col)

                sh.return_(sh.fresnel + sh.c_ops)

    @ctx_cls_hg
    def test_reverse_ops_vectors_hg(self, ctx_cls):
        """Test reverse operators on 2D/4D/Int vectors and RgbaF (HLSL/GLSL)."""
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('test_reverse_ops_vectors_hg', sh.RgbaF)(
                v2=sh.Float2,
                v4=sh.Float4,
                rgba=sh.RgbaF,
                iv2=sh.Int2,
                iv3=sh.Int3,
                iv4=sh.Int4,
                i=sh.Int,
            ):
                sh.r2 = (1.0 + sh.v2) - (1.0 / sh.v2) + (2.0 * sh.v2)
                sh.r4 = (1.0 + sh.v4) - (1.0 / sh.v4) + (2.0 * sh.v4)
                sh.ri2 = 1 + sh.iv2
                sh.ri3 = (1 - sh.iv3) + (10 / sh.iv3) + (sh.i + sh.iv3)
                sh.ri4 = 2 * sh.iv4
                sh.out_rgba = (1.0 - sh.rgba) * 2.0
                sh.return_(sh.out_rgba)


class TestReverseOperatorsPrecedence:
    """Tests for operator order and parenthesization with reverse operators."""

    @ctx_cls_hgo
    def test_reverse_ops_precedence(self, ctx_cls):
        """Test non-commutative order and parenthesization of compound/negated RHS."""
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('test_reverse_ops_precedence', sh.Float)(
                a=sh.Float,
                b=sh.Float,
                v1=sh.Float3,
                v2=sh.Float3,
            ):
                # Non-commutative subtraction with compound RHS
                sh.r1 = 1.0 - (sh.a + sh.b)
                sh.r2 = 1.0 - (sh.a - sh.b)

                # Non-commutative division with compound RHS
                sh.r3 = 1.0 / (sh.a * sh.b)
                sh.r4 = 1.0 / (sh.a / sh.b)
                sh.r5 = 1.0 / (sh.a + sh.b)

                # Subtraction with negated RHS
                sh.r6 = 1.0 - (-sh.a)
                sh.r7 = 1.0 - (-(sh.a + sh.b))
                sh.r8 = sh.a - (-sh.b)

                # Compound reverse expressions used as operands
                sh.r9 = 2.0 * (1.0 - sh.a)
                sh.r10 = (1.0 - sh.a) * (1.0 + sh.b)

                # Vector non-commutative & negation precedence
                sh.vr1 = 1.0 - (sh.v1 + sh.v2)
                sh.vr2 = 1.0 / (sh.v1 * sh.v2)
                sh.vr3 = 1.0 - (-sh.v1)
                sh.vr4 = (sh.a + sh.b) - (sh.v1 + sh.v2)

                sh.return_(
                    sh.r1 + sh.r2 + sh.r3 + sh.r4 + sh.r5
                    + sh.r6 + sh.r7 + sh.r8 + sh.r9 + sh.r10
                    + sh.vr1.x + sh.vr2.x + sh.vr3.x + sh.vr4.x
                )

    @ctx_cls_hgo
    def test_reverse_ops_expr_strings(self, ctx_cls):
        """Directly verify emitted expression strings and result types."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('f')(
                a=sh.Float, b=sh.Float, v1=sh.Float3, v2=sh.Float3
            ):
                assert str(1.0 - (sh.a + sh.b)) == '1.0 - (a + b)'
                assert str(1.0 / (sh.a * sh.b)) == '1.0 / (a * b)'
                assert str(1.0 - (-sh.a)) == '1.0 - (-a)'
                assert str(sh.a - (-sh.b)) == 'a - (-b)'
                assert str(1.0 - (sh.v1 + sh.v2)) == '1.0 - (v1 + v2)'
                assert str(1.0 / (sh.v1 * sh.v2)) == '1.0 / (v1 * v2)'
                assert str(1.0 - (-sh.v1)) == '1.0 - (-v1)'
                assert isinstance(1.0 - sh.a, sh.Float._get_dtype())
                assert isinstance(1.0 - sh.v1, sh.Float3._get_dtype())


class TestReverseOperatorsTypeRejection:
    """Tests that invalid cross-type reverse operations raise TypeError."""

    @ctx_cls_hgo
    def test_reject_invalid_scalar_ops(self, ctx_cls):
        """Invalid cross-type operations on scalars raise TypeError."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('test_reject')(
                f=sh.Float, i=sh.Int, b=sh.Bool, v=sh.Float3, c=sh.RgbF
            ):
                # Float literal with Int
                with pytest.raises(TypeError):
                    _ = 1.5 + sh.i
                with pytest.raises(TypeError):
                    _ = 1.5 - sh.i
                with pytest.raises(TypeError):
                    _ = 1.5 * sh.i
                with pytest.raises(TypeError):
                    _ = 1.5 / sh.i

                # Python bool with Float, Int, Float3
                with pytest.raises(TypeError):
                    _ = True + sh.f
                with pytest.raises(TypeError):
                    _ = False - sh.f
                with pytest.raises(TypeError):
                    _ = True * sh.i
                with pytest.raises(TypeError):
                    _ = True / sh.v

                # String with Float, Float3
                with pytest.raises(TypeError):
                    _ = '1.0' + sh.f
                with pytest.raises(TypeError):
                    _ = '1.0' - sh.v

                # Cross-type shader scalars and vectors
                with pytest.raises(TypeError):
                    _ = sh.f + sh.i
                with pytest.raises(TypeError):
                    _ = sh.i + sh.f
                with pytest.raises(TypeError):
                    _ = sh.i + sh.v
                with pytest.raises(TypeError):
                    _ = sh.v + sh.i
                with pytest.raises(TypeError):
                    _ = sh.c + sh.v
                with pytest.raises(TypeError):
                    _ = sh.v + sh.c

                # Bool does not support arithmetic
                with pytest.raises(TypeError):
                    _ = 1.0 + sh.b

                # Sequence literal cannot be added directly to vector
                with pytest.raises(TypeError):
                    _ = (1.0, 2.0, 3.0) + sh.v

    @ctx_cls_hg
    def test_reject_invalid_vector_ops_hg(self, ctx_cls):
        """Invalid cross-type operations on Int vectors and mismatched dims."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('test_reject')(
                f=sh.Float, f2=sh.Float2, f3=sh.Float3, iv3=sh.Int3
            ):
                with pytest.raises(TypeError):
                    _ = 1.5 + sh.iv3
                with pytest.raises(TypeError):
                    _ = 1.5 - sh.iv3
                with pytest.raises(TypeError):
                    _ = 1.5 * sh.iv3
                with pytest.raises(TypeError):
                    _ = 1.5 / sh.iv3
                with pytest.raises(TypeError):
                    _ = sh.iv3 + 1.5
                with pytest.raises(TypeError):
                    _ = sh.f + sh.iv3
                with pytest.raises(TypeError):
                    _ = sh.iv3 + sh.f
                with pytest.raises(TypeError):
                    _ = True + sh.iv3
                with pytest.raises(TypeError):
                    _ = sh.f2 + sh.f3
