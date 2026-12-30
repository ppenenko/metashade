# Copyright 2025 Pavlo Penenko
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

import io
import os
import tempfile
import pytest

from metashade.modules import export
from metashade.targets.glsl import frag
from metashade.targets.glsl.util import glslang
from metashade.util.testing import (
    ctx_cls_hg,
    ctx_cls_hgo,
    GlslTestContext,
    HlslTestContext,
    OslTestContext,
)


def _func(sh) -> 'Float4':
    sh.arr = sh.array(sh.Float4, (2,))()
    sh.arr[0] = sh.Float4(1.0)
    sh.arr[1] = sh.Float4(0.0)
    sh.f4A = sh.arr[0] + sh.arr[1]

    sh.return_(sh.f4A)


@export
def _copy_and_scale_array(
    sh,
    src: 'Array[Float, 3]',
    dst: 'Out[Array[Float, 3]]',
    acc: 'InOut[Array[Float, 3]]',
):
    with sh.for_(i=len(src)):
        dst[sh.i] = src[sh.i] * 2.0
        acc[sh.i] += dst[sh.i]


class TestArrays:
    @ctx_cls_hg
    def test_arrays(self, ctx_cls):
        with ctx_cls(dummy_entry_point = True) as sh:
            sh.instantiate(_func)

    @ctx_cls_hgo
    def test_array_1d_int_dim(self, ctx_cls):
        with ctx_cls(dummy_entry_point = True) as sh:
            with sh.function('sum_1d', sh.Float)():
                assert sh.array(sh.Float, 3) is sh.array(sh.Float, (3,))
                sh.arr = sh.array(sh.Float, 3)()
                assert len(sh.arr) == 3

                sh.arr[0] = 1.0
                sh.arr[1] = 2.0
                sh.arr[2] = 3.0

                sh.total = sh.Float(0.0)
                with sh.for_(i=len(sh.arr)):
                    sh.arr[sh.i] += 1.0
                    sh.total += sh.arr[sh.i]

                sh.return_(sh.total)

    @ctx_cls_hgo
    def test_array_init(self, ctx_cls):
        with ctx_cls(dummy_entry_point = True) as sh:
            with sh.function('array_init', sh.Float)():
                sh.a = sh.array(sh.Float, 3)([1.0, 2.0, 3.0])
                sh.v = sh.array(sh.Float3, 2)([
                    sh.Float3(1.0),
                    sh.Float3(2.0),
                ])

                # Copy-initialization at declaration
                sh.b = sh.a
                # Explicit copy-constructor initialization
                sh.d = sh.array(sh.Float, 3)(sh.b)

                # Whole-array assignment to an existing array
                sh.c = sh.array(sh.Float, 3)()
                sh.c = sh.d

                # Compound operators on elements
                sh.c[0] += 1.0
                sh.c[1] -= 0.5
                sh.c[2] *= 2.0
                sh.c[0] /= 2.0

                sh.return_(sh.c[0] + sh.c[1] + sh.c[2] + sh.v[0].x)

    @ctx_cls_hgo
    def test_array_multidim(self, ctx_cls):
        with ctx_cls(dummy_entry_point = True) as sh:
            with sh.function('array_multidim', sh.Float3)():
                assert (
                    sh.array(sh.array(sh.Float3, 3), 2)
                    is sh.array(sh.Float3, (2, 3))
                )

                sh.m = sh.array(sh.Float3, (2, 3))()
                assert len(sh.m) == 2
                assert len(sh.m[0]) == 3

                sh.m2 = sh.array(sh.Float3, (2, 3))([
                    [sh.Float3(1.0), sh.Float3(2.0), sh.Float3(3.0)],
                    [sh.Float3(4.0), sh.Float3(5.0), sh.Float3(6.0)],
                ])

                sh.r0 = sh.array(sh.Float3, 3)([
                    sh.Float3(1.0), sh.Float3(2.0), sh.Float3(3.0),
                ])
                sh.r1 = sh.array(sh.Float3, 3)([
                    sh.Float3(4.0), sh.Float3(5.0), sh.Float3(6.0),
                ])
                sh.m3 = sh.array(sh.Float3, (2, 3))([sh.r0, sh.r1])

                with sh.for_(i=len(sh.m)):
                    with sh.for_(j=len(sh.m[0])):
                        sh.m[sh.i][sh.j] = sh.m2[sh.i][sh.j] + sh.m3[sh.i][sh.j]

                sh.m[0][1] += sh.Float3(1.0)
                sh.row = sh.m2[0]
                sh.m[1] = sh.row

                sh.cube = sh.array(sh.Float, (2, 2, 2))([
                    [[1.0, 2.0], [3.0, 4.0]],
                    [[5.0, 6.0], [7.0, 8.0]],
                ])
                sh.cube[1][0][1] += 1.0

                sh.return_(sh.m[0][1] + sh.m[1][2] + sh.Float3(sh.cube[1][0][1]))

    @ctx_cls_hg
    def test_array_swizzle_write_mask(self, ctx_cls):
        with ctx_cls(dummy_entry_point = True) as sh:
            with sh.function('array_swizzle', sh.Float4)(idx=sh.Int):
                sh.arr = sh.array(sh.Float4, 2)([
                    sh.Float4(1.0),
                    sh.Float4(2.0),
                ])

                sh.xyz = sh.arr[0].xyz
                sh.xy = sh.arr[sh.idx].xy
                sh.w = sh.arr[1].w

                sh.arr[0].xyz = sh.Float3(3.0)
                sh.arr[sh.idx].xy = sh.arr[0].zw
                sh.arr[1].x = 4.0

                sh.arr[0].xyz += sh.xyz
                sh.arr[sh.idx].xy *= sh.xy
                sh.arr[1].w -= sh.w

                sh.m = sh.array(sh.Float4, (2, 2))()
                sh.m[0][1] = sh.Float4(1.0)
                sh.m[0][1].xy = sh.Float2(2.0)
                sh.m[0][1].zw += sh.Float2(3.0)

                sh.colors = sh.array(sh.RgbaF, 2)()
                sh.colors[0] = sh.RgbaF(1.0)
                sh.colors[0].rgb = sh.RgbF(0.5)
                sh.colors[0].rgb += sh.RgbF(0.25)

                sh.return_(
                    sh.arr[0] + sh.arr[1] + sh.m[0][1]
                    + sh.Float4(xyz=sh.colors[0].rgb, w=1.0)
                )

    def test_array_osl_component_access(self):
        with OslTestContext(dummy_entry_point = True) as sh:
            with sh.function('osl_array_components', sh.Float)(idx=sh.Int):
                sh.vecs = sh.array(sh.Float3, 2)([
                    sh.Float3(1.0),
                    sh.Float3(2.0),
                ])
                sh.vecs[0].x = 3.0
                sh.vecs[sh.idx].y += 1.0

                sh.cols = sh.array(sh.RgbF, 2)([
                    sh.RgbF(0.5),
                    sh.RgbF(0.25),
                ])
                sh.cols[0].r = 1.0
                sh.cols[1].g += 0.5

                sh.grid = sh.array(sh.Float3, (2, 2))()
                sh.grid[1][0] = sh.Float3(1.0)
                sh.grid[1][0].z += 2.0

                sh.return_(
                    sh.vecs[0].x + sh.vecs[1].y + sh.cols[0].r + sh.grid[1][0].z
                )

    @ctx_cls_hgo
    def test_array_function_params(self, ctx_cls):
        with ctx_cls() as sh:
            with sh.function('accumulate', sh.Float)(
                src=sh.array(sh.Float, 3),
                dst=sh.Out(sh.array(sh.Float, 3)),
                acc=sh.InOut(sh.array(sh.Float, 3)),
            ):
                sh.dst = sh.src
                sh.total = sh.Float(0.0)
                with sh.for_(i=len(sh.src)):
                    sh.acc[sh.i] += sh.src[sh.i]
                    sh.total += sh.acc[sh.i]
                sh.return_(sh.total)

            sh.instantiate(_copy_and_scale_array)

            with sh.entry_point('main')():
                sh.a = sh.array(sh.Float, 3)([1.0, 2.0, 3.0])
                sh.b = sh.array(sh.Float, 3)()
                sh.c = sh.array(sh.Float, 3)([0.0, 0.0, 0.0])
                sh.s = sh.accumulate(src=sh.a, dst=sh.b, acc=sh.c)
                sh._copy_and_scale_array(src=sh.a, dst=sh.b, acc=sh.c)

    @ctx_cls_hgo
    def test_array_multidim_function_params(self, ctx_cls):
        with ctx_cls() as sh:
            with sh.function('add_grid')(
                src=sh.array(sh.Float3, (2, 3)),
                dst=sh.Out(sh.array(sh.Float3, (2, 3))),
                acc=sh.InOut(sh.array(sh.Float3, (2, 3))),
            ):
                sh.dst = sh.src
                with sh.for_(i=len(sh.src)):
                    with sh.for_(j=len(sh.src[0])):
                        sh.acc[sh.i][sh.j] += sh.src[sh.i][sh.j]

            with sh.entry_point('main')():
                sh.g0 = sh.array(sh.Float3, (2, 3))([
                    [sh.Float3(1.0), sh.Float3(2.0), sh.Float3(3.0)],
                    [sh.Float3(4.0), sh.Float3(5.0), sh.Float3(6.0)],
                ])
                sh.g1 = sh.array(sh.Float3, (2, 3))()
                sh.g2 = sh.g0
                sh.add_grid(src=sh.g0, dst=sh.g1, acc=sh.g2)

    @ctx_cls_hg
    def test_array_struct_and_uniforms(self, ctx_cls):
        with ctx_cls(dummy_entry_point = True) as sh:
            with sh.uniform_buffer(
                name='cb',
                dx_register=0,
                vk_set=0,
                vk_binding=0,
            ):
                sh.uniform('g_arr', sh.array(sh.Float4, 2))
                sh.uniform('g_grid', sh.array(sh.Float4, (2, 2)))

            sh.struct('Palette')(
                colors=sh.array(sh.Float4, 2),
                grid=sh.array(sh.Float4, (2, 2)),
            )

            sh.struct('Entry')(
                val=sh.Float4,
                weight=sh.Float,
            )

            with sh.function('fill_palette')(p=sh.Out(sh.Palette)):
                sh.p.colors = sh.g_arr
                sh.p.grid = sh.g_grid
                sh.p.colors[0].xyz = sh.Float3(1.0)
                sh.p.grid[1][0].xy += sh.Float2(0.5)

            with sh.function('use_structs', sh.Float4)():
                sh.p = sh.Palette(
                    colors=[sh.Float4(1.0), sh.Float4(2.0)],
                    grid=sh.g_grid,
                )
                sh.entries = sh.array(sh.Entry, 2)()
                sh.entries[0].val = sh.p.colors[0]
                sh.entries[0].weight = 1.0
                sh.entries[0].weight += 0.5
                sh.entries[0].val.xyz += sh.Float3(0.25)
                sh.entries[1] = sh.entries[0]

                sh.return_(
                    sh.entries[1].val * sh.entries[1].weight + sh.g_arr[1]
                )

    def test_array_struct_osl(self):
        with OslTestContext(dummy_entry_point = True) as sh:
            sh.struct('Palette')(
                colors=sh.array(sh.RgbF, 2),
                grid=sh.array(sh.Float, (2, 2)),
            )
            sh.struct('Entry')(
                col=sh.RgbF,
                weight=sh.Float,
            )

            with sh.function('fill_palette')(p=sh.Out(sh.Palette)):
                sh.p.colors[0] = sh.RgbF(1.0)
                sh.p.colors[1] = sh.RgbF(0.5)
                sh.p.colors[0].r += 0.25
                sh.p.grid[1][0] = 2.0
                sh.p.grid[1][0] += 0.5

            with sh.function('use_structs', sh.RgbF)():
                sh.p = sh.Palette(
                    colors=[sh.RgbF(1.0), sh.RgbF(0.5)],
                    grid=[[1.0, 2.0], [3.0, 4.0]],
                )
                sh.entries = sh.array(sh.Entry, 2)()
                sh.entries[0].col = sh.p.colors[0]
                sh.entries[0].weight = sh.p.grid[1][0]
                sh.entries[0].weight += 0.5
                sh.entries[1] = sh.entries[0]
                sh.return_(sh.entries[1].col * sh.entries[1].weight)

    def test_array_glsl_400_compat(self):
        """GLSL 400 (MaterialX) supports 1D T[N](...) init and emulates multi-dim arrays as 1D."""
        buf = io.StringIO()
        sh = frag.Generator(buf, glsl_version='400')

        with sh.function('add_grid')(
            src=sh.array(sh.Float4, (2, 3)),
            dst=sh.Out(sh.array(sh.Float4, (2, 3))),
        ):
            sh.dst = sh.src
            with sh.for_(i=len(sh.src)):
                with sh.for_(j=len(sh.src[0])):
                    sh.dst[sh.i][sh.j] += sh.src[sh.i][sh.j]

        with sh.function('main')():
            sh.a = sh.array(sh.Float4, 2)([sh.Float4(1.0), sh.Float4(2.0)])
            sh.m = sh.array(sh.Float4, (2, 3))([
                [sh.Float4(1.0), sh.Float4(2.0), sh.Float4(3.0)],
                [sh.Float4(4.0), sh.Float4(5.0), sh.Float4(6.0)],
            ])
            sh.out_m = sh.array(sh.Float4, (2, 3))()
            sh.add_grid(src=sh.m, dst=sh.out_m)
            sh.row = sh.out_m[1]
            sh.out_m[0] = sh.row
            sh.out_m[0][2].xyz += sh.Float3(0.5)
            sh.b = sh.a[0] + sh.out_m[0][2]

        src = buf.getvalue()
        assert 'vec4[2](vec4(1.0), vec4(2.0))' in src
        assert 'vec4 m[6] = vec4[6](' in src
        assert 'dst[i * 3 + j] += src[i * 3 + j];' in src
        assert 'vec4 row[3] = vec4[3](out_m[3], out_m[4], out_m[5]);' in src

        with tempfile.NamedTemporaryFile('w', suffix='.frag', delete=False) as f:
            f.write(src)
            src_path = f.name
        try:
            glslang.compile(
                src_path=src_path,
                target_env='opengl',
                shader_stage='frag',
                output_path=os.devnull,
            )
        finally:
            os.unlink(src_path)

    @ctx_cls_hgo
    def test_array_validation_errors(self, ctx_cls):
        with ctx_cls(no_file = True) as sh:
            # Invalid dimensions
            for bad_dims in (0, -1, (), (2, 0), (2, -3)):
                with pytest.raises(ValueError):
                    sh.array(sh.Float, bad_dims)

            for bad_dims in (1.5, True, (True,), '2', [2], (2, 1.5)):
                with pytest.raises(TypeError):
                    sh.array(sh.Float, bad_dims)

            # Invalid element type
            with pytest.raises(TypeError):
                sh.array(int, 2)

            # Returning arrays directly from functions is rejected
            with pytest.raises(TypeError, match='Returning arrays'):
                sh.function('bad_return', sh.array(sh.Float, 2))()

            # OSL rejects arrays of structs containing array fields
            if ctx_cls is OslTestContext:
                sh.struct('WithArr')(vals=sh.array(sh.Float, 2))
                with pytest.raises(NotImplementedError, match='OSL'):
                    sh.array(sh.WithArr, 2)

            with sh.function('check_errors')(
                arr_param=sh.array(sh.Float, 2),
                f=sh.Float,
            ):
                sh.arr = sh.array(sh.Float, 2)()

                # Bounds checks for literal int indices
                with pytest.raises(IndexError):
                    _ = sh.arr[-1]
                with pytest.raises(IndexError):
                    _ = sh.arr[2]
                with pytest.raises(IndexError):
                    sh.arr[2] = 1.0

                # Non-integer index types rejected
                for bad_idx in (1.5, True, '0', sh.f):
                    with pytest.raises(TypeError):
                        _ = sh.arr[bad_idx]

                # Element type mismatch on assignment
                with pytest.raises(ArithmeticError):
                    sh.arr[0] = sh.Float3(1.0)

                # Initializer length mismatch
                with pytest.raises(ValueError):
                    sh.array(sh.Float, 2)([1.0])
                with pytest.raises(ValueError):
                    sh.array(sh.Float, 2)([1.0, 2.0, 3.0])

                # Initializer element type mismatch
                with pytest.raises(TypeError):
                    sh.array(sh.Float, 2)([1.0, True])
                with pytest.raises(TypeError):
                    sh.array(sh.Int, 2)([1, 2.5])
                with pytest.raises(TypeError):
                    sh.array(sh.Float, 2)(sh.array(sh.Float, 3)())

                # Modifying rvalue array element or write mask rejected
                rval_f = sh.array(sh.Float, 2)([1.0, 2.0])
                with pytest.raises(RuntimeError, match='rvalue'):
                    rval_f[0] = 3.0

                rval_v = sh.array(sh.Float3, 2)([sh.Float3(1.0), sh.Float3(2.0)])
                with pytest.raises(RuntimeError, match='rvalue'):
                    rval_v[0].x = 1.0

                # HLSL and OSL reject initializer list in non-declaration contexts
                if ctx_cls in (HlslTestContext, OslTestContext):
                    with pytest.raises(RuntimeError, match='initializer list'):
                        sh.arr = sh.array(sh.Float, 2)([1.0, 2.0])

                    with pytest.raises(RuntimeError, match='initializer list'):
                        sh.check_errors(
                            arr_param=sh.array(sh.Float, 2)([1.0, 2.0]),
                            f=sh.f,
                        )

                # OSL rejects passing a flattened multi-dim slice directly to a function
                # and rejects multi-component swizzles on array elements
                if ctx_cls is OslTestContext:
                    sh.grid = sh.array(sh.Float, (2, 2))()
                    with pytest.raises(RuntimeError, match='multi-dimensional array slice'):
                        sh.check_errors(
                            arr_param=sh.grid[0],
                            f=sh.f,
                        )

                    sh.v_arr = sh.array(sh.Float3, 2)()
                    with pytest.raises(AttributeError):
                        _ = sh.v_arr[0].xy
                    with pytest.raises(AttributeError):
                        sh.v_arr[0].xy = 1.0
