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

import pytest
from metashade.util.testing import (
    ctx_cls_hg,
    ctx_cls_hgo,
    GlslTestContext,
    HlslTestContext,
    OslTestContext,
)


class TestUIntAndBitwise:
    @ctx_cls_hg
    def test_uint_ops(self, ctx_cls):
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('test_uint_ops', sh.UInt)(
                a=sh.UInt, b=sh.UInt
            ):
                # Literals including > 2^31 - 1 (OSL bjhash seed)
                sh.c = sh.UInt(0xdeadbeef) + 13
                sh.c += sh.a
                sh.c -= sh.b
                sh.c *= 3
                sh.c /= 2

                # Bitwise binary operators and precedence (rotl32 pattern)
                sh.rot = (sh.c << 4) | (sh.c >> 28)
                sh.c ^= sh.rot
                sh.c &= 0xFFFF00FF
                sh.c |= 1
                sh.c <<= 2
                sh.c >>= 1

                # Bitwise NOT with simple, compound, and nested expressions
                sh.inv1 = ~sh.c
                sh.inv2 = ~(sh.a + sh.b)
                sh.inv3 = ~(~sh.a)

                # Comparisons
                with sh.if_(sh.inv1 > sh.inv2):
                    sh.c = sh.c ^ sh.inv3

                # Vector UInt types and vector bitwise ops
                sh.u2a = sh.UInt2(0)
                sh.u2b = sh.UInt2((0xdeadbeef, 1))
                sh.u2c = (sh.u2a ^ sh.u2b) & sh.u2b
                sh.u2c |= sh.u2b
                sh.u3 = sh.UInt3((1, 2, 3))
                sh.u4 = sh.UInt4((4, 5, 6, 7))
                sh.u4 = ~sh.u4

                sh.return_(sh.c + sh.u2c.x + sh.u3.z + sh.u4.w)

    @ctx_cls_hgo
    def test_int_bitwise(self, ctx_cls):
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('test_int_bitwise', sh.Float)(
                a=sh.Int, b=sh.Int, f=sh.Float
            ):
                sh.x = (sh.a & sh.b) | (sh.a ^ 7)
                sh.x ^= sh.b
                sh.x &= 255
                sh.x |= 1
                sh.x <<= 2
                sh.x >>= 1
                sh.y = ~sh.x
                sh.z = sh.f.to_int() + sh.y
                sh.return_(sh.z.to_float())

    @ctx_cls_hg
    def test_casts_and_bitcasts(self, ctx_cls):
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('test_casts_and_bitcasts', sh.Float)(
                f=sh.Float,
                f2=sh.Float2,
                f3=sh.Float3,
                f4=sh.Float4,
                i=sh.Int,
                u=sh.UInt,
            ):
                # Numeric scalar casts
                sh.fu = sh.u.to_float()
                sh.fi = sh.i.to_float()
                sh.ui = sh.i.to_uint()
                sh.uf = sh.f.to_uint()
                sh.iu = sh.u.to_int()
                sh.if_val = sh.f.to_int()

                # Scalar float <-> uint bitcasts
                sh.bits = sh.f.bitcast_to_uint()
                sh.f_roundtrip = sh.bits.bitcast_to_float()

                # Vector float <-> uint bitcasts
                sh.u2 = sh.f2.bitcast_to_uint()
                sh.f2_rt = sh.u2.bitcast_to_float()
                sh.u3 = sh.f3.bitcast_to_uint()
                sh.f3_rt = sh.u3.bitcast_to_float()
                sh.u4 = sh.f4.bitcast_to_uint()
                sh.f4_rt = sh.u4.bitcast_to_float()

                sh.return_(
                    sh.fu + sh.fi + sh.ui.to_float() + sh.uf.to_float()
                    + sh.iu.to_float() + sh.if_val.to_float()
                    + sh.f_roundtrip + sh.f2_rt.x + sh.f3_rt.y + sh.f4_rt.z
                )

    @pytest.mark.parametrize(
        'ctx_cls, expected_f2u, expected_u2f',
        [
            (GlslTestContext, 'floatBitsToUint(f)', 'uintBitsToFloat(u)'),
            (HlslTestContext, 'asuint(f)', 'asfloat(u)'),
        ],
        ids=['glsl', 'hlsl'],
    )
    def test_bitcast_expressions(self, ctx_cls, expected_f2u, expected_u2f):
        with ctx_cls(no_file=True) as sh:
            with sh.function('test_fn')(f=sh.Float, u=sh.UInt):
                u_res = sh.f.bitcast_to_uint()
                assert isinstance(u_res, sh.UInt._get_dtype())
                assert str(u_res) == expected_f2u

                f_res = sh.u.bitcast_to_float()
                assert isinstance(f_res, sh.Float._get_dtype())
                assert str(f_res) == expected_u2f

    @ctx_cls_hg
    @pytest.mark.parametrize(
        'make_value, value_type_name',
        [
            (lambda sh: True, 'bool'),
            (lambda sh: 1.5, 'float'),
            (lambda sh: sh.Int(1), 'Int'),
            (lambda sh: sh.Float(1.0), 'Float'),
        ],
        ids=['bool', 'float', 'Int', 'Float'],
    )
    def test_uint_type_mismatch(self, ctx_cls, make_value, value_type_name):
        with ctx_cls(no_file=True) as sh:
            value = make_value(sh)
            with pytest.raises(
                TypeError,
                match=f"Cannot initialize 'UInt' from '{value_type_name}'",
            ):
                sh.UInt(value)

    @ctx_cls_hg
    @pytest.mark.parametrize('bad_value', [-1, -42, 0x1_0000_0000])
    def test_uint_range_error(self, ctx_cls, bad_value):
        with ctx_cls(no_file=True) as sh:
            with pytest.raises(ValueError, match="out of 32-bit unsigned range"):
                sh.UInt(bad_value)

    @ctx_cls_hg
    def test_float_rejects_bitwise(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            with sh.function('test_fn')(a=sh.Float, b=sh.Float):
                with pytest.raises(TypeError):
                    _ = sh.a & sh.b
                with pytest.raises(TypeError):
                    _ = ~sh.a

    def test_osl_has_no_uint(self):
        with OslTestContext(no_file=True) as sh:
            assert not hasattr(sh, 'UInt')
            with sh.function('test_fn')(f=sh.Float, i=sh.Int):
                assert not hasattr(sh.f, 'to_uint')
                assert not hasattr(sh.i, 'to_uint')
                assert not hasattr(sh.f, 'bitcast_to_uint')
