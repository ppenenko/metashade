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
                sh.z = sh.f.static_cast(sh.Int) + sh.y
                sh.return_(sh.z.static_cast(sh.Float))

    @ctx_cls_hg
    def test_casts_and_bitcasts(self, ctx_cls):
        with ctx_cls(dummy_entry_point=True) as sh:
            with sh.function('test_casts_and_bitcasts', sh.Float)(
                f=sh.Float,
                f2=sh.Float2,
                f3=sh.Float3,
                f4=sh.Float4,
                i=sh.Int,
                i2=sh.Int2,
                u=sh.UInt,
            ):
                # Numeric scalar static_cast
                sh.fu = sh.u.static_cast(sh.Float)
                sh.fi = sh.i.static_cast(sh.Float)
                sh.ui = sh.i.static_cast(sh.UInt)
                sh.uf = sh.f.static_cast(sh.UInt)
                sh.iu = sh.u.static_cast(sh.Int)
                sh.if_val = sh.f.static_cast(sh.Int)

                # Vector numeric static_cast
                sh.f2_from_i2 = sh.i2.static_cast(sh.Float2)

                # Scalar bit_cast across all 6 ordered pairs of Float/Int/UInt
                sh.f_to_u = sh.f.bit_cast(sh.UInt)
                sh.f_to_i = sh.f.bit_cast(sh.Int)
                sh.u_to_f = sh.f_to_u.bit_cast(sh.Float)
                sh.i_to_f = sh.f_to_i.bit_cast(sh.Float)
                sh.i_to_u = sh.i.bit_cast(sh.UInt)
                sh.u_to_i = sh.u.bit_cast(sh.Int)

                # Vector bit_cast
                sh.u2 = sh.f2.bit_cast(sh.UInt2)
                sh.f2_rt = sh.u2.bit_cast(sh.Float2)
                sh.i2_from_u2 = sh.u2.bit_cast(sh.Int2)
                sh.u2_from_i2 = sh.i2_from_u2.bit_cast(sh.UInt2)
                sh.u3 = sh.f3.bit_cast(sh.UInt3)
                sh.f3_rt = sh.u3.bit_cast(sh.Float3)
                sh.i4 = sh.f4.bit_cast(sh.Int4)
                sh.f4_rt = sh.i4.bit_cast(sh.Float4)

                sh.return_(
                    sh.fu + sh.fi
                    + sh.ui.static_cast(sh.Float)
                    + sh.uf.static_cast(sh.Float)
                    + sh.iu.static_cast(sh.Float)
                    + sh.if_val.static_cast(sh.Float)
                    + sh.f2_from_i2.x
                    + sh.u_to_f + sh.i_to_f
                    + sh.i_to_u.static_cast(sh.Float)
                    + sh.u_to_i.static_cast(sh.Float)
                    + sh.f2_rt.x + sh.u2_from_i2.y.static_cast(sh.Float)
                    + sh.f3_rt.y + sh.f4_rt.z
                )

    @pytest.mark.parametrize(
        'ctx_cls, expected',
        [
            (
                GlslTestContext,
                {
                    ('f', 'UInt'): 'floatBitsToUint(f)',
                    ('f', 'Int'): 'floatBitsToInt(f)',
                    ('u', 'Float'): 'uintBitsToFloat(u)',
                    ('i', 'Float'): 'intBitsToFloat(i)',
                    ('i', 'UInt'): 'uint(i)',
                    ('u', 'Int'): 'int(u)',
                },
            ),
            (
                HlslTestContext,
                {
                    ('f', 'UInt'): 'asuint(f)',
                    ('f', 'Int'): 'asint(f)',
                    ('u', 'Float'): 'asfloat(u)',
                    ('i', 'Float'): 'asfloat(i)',
                    ('i', 'UInt'): 'asuint(i)',
                    ('u', 'Int'): 'asint(u)',
                },
            ),
        ],
        ids=['glsl', 'hlsl'],
    )
    def test_bit_cast_expressions(self, ctx_cls, expected):
        with ctx_cls(no_file=True) as sh:
            with sh.function('test_fn')(f=sh.Float, i=sh.Int, u=sh.UInt):
                for (src_name, dst_name), expr in expected.items():
                    dst_factory = getattr(sh, dst_name)
                    res = getattr(sh, src_name).bit_cast(dst_factory)
                    assert isinstance(res, dst_factory._get_dtype())
                    assert str(res) == expr

    @ctx_cls_hg
    @pytest.mark.parametrize(
        'op_name, src_name, dst_name, match',
        [
            ('bit_cast', 'f', 'Float', 'same underlying numeric type'),
            ('bit_cast', 'i', 'Int', 'same underlying numeric type'),
            ('bit_cast', 'u', 'UInt', 'same underlying numeric type'),
            ('bit_cast', 'f3', 'Float3', 'same underlying numeric type'),
            ('bit_cast', 'rgb', 'Float3', 'same underlying numeric type'),
            ('static_cast', 'f', 'Float', 'same underlying numeric type'),
            ('static_cast', 'u', 'UInt', 'same underlying numeric type'),
            ('bit_cast', 'f3', 'UInt', 'mismatched dimensions'),
            ('bit_cast', 'f', 'UInt2', 'mismatched dimensions'),
            ('bit_cast', 'f2', 'UInt3', 'mismatched dimensions'),
            ('static_cast', 'f3', 'UInt', 'mismatched dimensions'),
            ('bit_cast', 'f', 'Bool', "Cannot bit_cast 'Float' to 'Bool'"),
            ('static_cast', 'f', 'Bool', "Cannot static_cast 'Float' to 'Bool'"),
        ],
    )
    def test_invalid_casts(self, ctx_cls, op_name, src_name, dst_name, match):
        with ctx_cls(no_file=True) as sh:
            with sh.function('test_fn')(
                f=sh.Float,
                i=sh.Int,
                u=sh.UInt,
                f2=sh.Float2,
                f3=sh.Float3,
                rgb=sh.RgbF,
            ):
                src = getattr(sh, src_name)
                dst = getattr(sh, dst_name)
                with pytest.raises(TypeError, match=match):
                    getattr(src, op_name)(dst)

    @ctx_cls_hg
    def test_cast_non_dtype_target(self, ctx_cls):
        with ctx_cls(no_file=True) as sh:
            with sh.function('test_fn')(f=sh.Float):
                with pytest.raises(TypeError, match="must be a Metashade dtype"):
                    sh.f.bit_cast(int)
                with pytest.raises(TypeError, match="must be a Metashade dtype"):
                    sh.f.static_cast(float)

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

    def test_osl_has_no_uint_or_bit_cast(self):
        with OslTestContext(no_file=True) as sh:
            assert not hasattr(sh, 'UInt')
            with sh.function('test_fn')(
                f=sh.Float, i=sh.Int, f3=sh.Float3
            ):
                assert not hasattr(sh.f, 'bit_cast')
                assert not hasattr(sh.i, 'bit_cast')
                assert not hasattr(sh.f3, 'bit_cast')
