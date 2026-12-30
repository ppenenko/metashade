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
Tests for struct definition and acquisition.
"""

from __future__ import annotations

import pytest
from metashade.util.testing import ctx_cls_hg, ctx_cls_hgo, HlslTestContext


class TestStructDefinition:
    """Tests for defining structs with sh.struct()."""

    @ctx_cls_hg
    def test_struct_emission(self, ctx_cls):
        """Test that sh.struct() emits correct code and compiles."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.struct('TestStruct')(
                a=sh.Float,
                b=sh.Float3,
                c=sh.Float2
            )

    @ctx_cls_hgo
    def test_struct_registration(self, ctx_cls):
        """Test that struct type is registered on generator."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.struct('MyStruct')(x=sh.Float, y=sh.Float)
            
            # Struct type should be accessible
            assert hasattr(sh, 'MyStruct')

    @ctx_cls_hgo
    def test_struct_out_params(self, ctx_cls):
        """Test out and inout parameters of struct types."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.struct('Pair')(x=sh.Float, y=sh.Float)

            with sh.function('fill')(dst=sh.Out(sh.Pair)):
                sh.dst.x = 1.0
                sh.dst.y = 2.0

            with sh.function('swap')(pair=sh.InOut(sh.Pair)):
                sh.tmp = sh.pair.x
                sh.pair.x = sh.pair.y
                sh.pair.y = sh.tmp


    def _generate_test_uniforms(self, sh):
        with sh.uniform_buffer(
            name='cb',
            dx_register=0,
            vk_set=0,
            vk_binding=0
        ):
            sh.uniform('g_f3A', sh.Float3)
            sh.uniform('g_f3B', sh.Float3)

    def _generate_ps_main_decl(self, sh, ctx, out_type=None):
        out_type = out_type or sh.Float4
        if isinstance(ctx, HlslTestContext):
            with sh.ps_output('PsOut') as PsOut:
                PsOut.SV_Target('color', out_type)
            return sh.entry_point(ctx._entry_point_name, sh.PsOut)()
        else:
            sh.out_f4Color = sh.stage_output(out_type, location = 0)
            return sh.entry_point(ctx._entry_point_name)()

    @ctx_cls_hg
    def test_struct_emit_false(self, ctx_cls):
        """Test that emit=False registers type without emitting code.
        
        Writes struct definition directly to file first, then acquires
        without emission, then uses it in a function.
        """
        ctx = ctx_cls(dummy_entry_point = False)
        with ctx as sh:
            self._generate_test_uniforms(sh)

            # Write struct definition directly (simulates external definition)
            sh // 'The struct defined in the target language'
            if isinstance(ctx, HlslTestContext):
                sh._emit('struct ExternStruct { float3 response; float3 throughput; };\n\n')
            else:
                sh._emit('struct ExternStruct { vec3 response; vec3 throughput; };\n\n')
            
            # Acquire the struct without emitting code
            sh.struct('ExternStruct', emit = False)(
                response = sh.Float3,
                throughput = sh.Float3
            )
            
            # Type should be registered
            assert hasattr(sh, 'ExternStruct')
            
            # Use the acquired struct in a function
            with sh.function('computeStruct', sh.ExternStruct)(
                a = sh.Float3, b = sh.Float3
            ):
                sh // 'Now, use the struct'
                sh.result = sh.ExternStruct()
                sh.result.response = sh.a
                sh.result.throughput = sh.b
                sh.return_(sh.result)

            # Use in main shader to force compilation
            with self._generate_ps_main_decl(sh, ctx, sh.Float4):
                sh.s = sh.computeStruct(a = sh.g_f3A, b = sh.g_f3B)
                # Output flattened result
                sh.final_color = sh.Float4(
                    xyz = sh.s.response + sh.s.throughput, 
                    w = 1.0
                )
                
                if isinstance(ctx, HlslTestContext):
                    sh.out_struct = sh.PsOut()
                    sh.out_struct.color = sh.final_color
                    sh.return_(sh.out_struct)
                else:
                    sh.out_f4Color = sh.final_color

    @ctx_cls_hg
    def test_struct_constructor_init(self, ctx_cls):
        """Test one-line struct initialization via kwargs."""
        ctx = ctx_cls(dummy_entry_point = False)
        with ctx as sh:
            self._generate_test_uniforms(sh)

            sh.struct('BSDF')(
                response = sh.Float3,
                throughput = sh.Float3
            )

            with sh.function('testConstructorInit', sh.BSDF)(
                a = sh.Float3, b = sh.Float3
            ):
                sh // 'Constructor-style initialization with scalar broadcast'
                sh.result = sh.BSDF(
                    response = sh.Float3(0),
                    throughput = sh.Float3(1)
                )

                sh // 'With lvalue members'
                sh.from_args = sh.BSDF(response = sh.a, throughput = sh.b)

                sh // 'Overwrite a member after construction'
                sh.result.response = sh.from_args.response

                sh.return_(sh.result)

            with self._generate_ps_main_decl(sh, ctx, sh.Float4):
                sh.bsdf = sh.testConstructorInit(
                    a = sh.g_f3A, b = sh.g_f3B
                )

                sh.final = sh.Float4(
                    xyz = sh.bsdf.response + sh.bsdf.throughput,
                    w = 1.0
                )

                if isinstance(ctx, HlslTestContext):
                    sh.out_struct = sh.PsOut()
                    sh.out_struct.color = sh.final
                    sh.return_(sh.out_struct)
                else:
                    sh.out_f4Color = sh.final

    @ctx_cls_hg
    def test_struct_emit_false_in_function(self, ctx_cls):
        """Test that acquired struct can be used as function return type."""
        ctx = ctx_cls(dummy_entry_point = False)
        with ctx as sh:
            self._generate_test_uniforms(sh)

            # Write struct definition directly
            sh // 'The struct defined in the target language'
            if isinstance(ctx, HlslTestContext):
                sh._emit('struct BSDF { float3 response; float3 throughput; };\n\n')
            else:
                sh._emit('struct BSDF { vec3 response; vec3 throughput; };\n\n')
            
            # Acquire struct without emission
            sh.struct('BSDF', emit = False)(
                response = sh.Float3,
                throughput = sh.Float3
            )
            
            # Define a function that returns the struct using Metashade
            # This verifies the struct type works in function signatures and bodies
            with sh.function('getBsdf', sh.BSDF)(
                r = sh.Float3, t = sh.Float3
            ):
                sh // 'Now, use the struct'
                sh.b = sh.BSDF()
                sh.b.response = sh.r
                sh.b.throughput = sh.t
                sh.return_(sh.b)

            # Use in main shader
            with self._generate_ps_main_decl(sh, ctx, sh.Float4):
                sh.bsdf = sh.getBsdf(r = sh.g_f3A, t = sh.g_f3B)
                
                sh.final = sh.Float4(
                    xyz = sh.bsdf.response * sh.bsdf.throughput,
                    w = 1.0
                )

                if isinstance(ctx, HlslTestContext):
                    sh.out_struct = sh.PsOut()
                    sh.out_struct.color = sh.final
                    sh.return_(sh.out_struct)
                else:
                    sh.out_f4Color = sh.final


class TestStructDefaults:
    """Tests for dataclass-style default member values on structs."""

    @ctx_cls_hgo
    def test_struct_default_init(self, ctx_cls):
        """Test all-defaulted struct: zero-arg init, partial and full overrides."""
        with ctx_cls(dummy_entry_point=True) as sh:
            sh.struct('BSDF')(
                response=(sh.Float3, 0),
                throughput=(sh.Float3, 1),
            )

            with sh.function('testDefaultInit', sh.BSDF)(
                a=sh.Float3, b=sh.Float3
            ):
                sh // 'All-defaulted construction'
                sh.default_bsdf = sh.BSDF()

                sh // 'Partial override (response only)'
                sh.override_response = sh.BSDF(response=sh.a)

                sh // 'Partial override (throughput only, scalar broadcast)'
                sh.override_throughput = sh.BSDF(throughput=0.5)

                sh // 'Full override with explicit kwargs'
                sh.full_override = sh.BSDF(response=sh.a, throughput=sh.b)

                sh // 'Mutate member after default construction'
                sh.default_bsdf.response = (
                    sh.override_response.response
                    + sh.override_throughput.throughput
                    + sh.full_override.throughput
                )
                sh.return_(sh.default_bsdf)

    @ctx_cls_hgo
    def test_struct_partial_defaults(self, ctx_cls):
        """Test structs where only a subset of members have defaults."""
        with ctx_cls(dummy_entry_point=True) as sh:
            sh.struct('Material')(
                albedo=sh.Float3,
                roughness=(sh.Float, 0.5),
                metallic=(sh.Float, 0.0),
                double_sided=(sh.Bool, False),
            )

            with sh.function('testPartialDefaults', sh.Material)(
                color=sh.Float3
            ):
                sh // 'Supply only required member; defaults fill the rest'
                sh.m1 = sh.Material(albedo=sh.color)

                sh // 'Supply required member and override one default'
                sh.m2 = sh.Material(albedo=sh.color, metallic=1.0)

                sh // 'Override all members'
                sh.m3 = sh.Material(
                    albedo=sh.color,
                    roughness=0.25,
                    metallic=0.8,
                    double_sided=True,
                )

                sh.m1.roughness = sh.m2.metallic + sh.m3.roughness
                sh.return_(sh.m1)

    @ctx_cls_hgo
    def test_struct_defaults_as_params(self, ctx_cls):
        """Test defaulted structs as In, Out, and InOut function parameters."""
        with ctx_cls(dummy_entry_point=True) as sh:
            sh.struct('BSDF')(
                response=(sh.Float3, 0),
                throughput=(sh.Float3, 1),
            )
            sh.struct('Material')(
                albedo=sh.Float3,
                roughness=(sh.Float, 0.5),
            )

            with sh.function('evalBsdf')(
                inp=sh.BSDF,
                out_b=sh.Out(sh.BSDF),
                inout_b=sh.InOut(sh.BSDF),
                mat=sh.In(sh.Material),
            ):
                sh.tmp = sh.BSDF()
                sh.out_b.response = sh.tmp.response + sh.inp.response * sh.mat.albedo
                sh.out_b.throughput = sh.tmp.throughput
                sh.inout_b.response = sh.inout_b.response + sh.out_b.response

            with sh.function('runEval', sh.BSDF)():
                sh.b_in = sh.BSDF()
                sh.b_out = sh.BSDF()
                sh.b_inout = sh.BSDF(response=sh.Float3(0.5))
                sh.mat = sh.Material(albedo=sh.Float3(1))
                sh.evalBsdf(
                    inp=sh.b_in,
                    out_b=sh.b_out,
                    inout_b=sh.b_inout,
                    mat=sh.mat,
                )
                sh.return_(sh.b_inout)

    @ctx_cls_hg
    def test_struct_nested_defaults(self, ctx_cls):
        """Test nested structs with defaults and plain outer struct."""
        with ctx_cls(dummy_entry_point=True) as sh:
            sh.struct('Inner')(
                x=(sh.Float, 1.0),
                y=(sh.Float, 2.0),
            )
            sh.struct('Outer')(
                inner=(sh.Inner, sh.Inner()),
                scale=(sh.Float, 3.0),
            )
            sh.struct('PlainOuter')(
                inner=sh.Inner,
                scale=sh.Float,
            )

            with sh.function('testNested', sh.Outer)():
                sh // 'All-defaulted nested struct'
                sh.o1 = sh.Outer()

                sh // 'Override inner with partially-overridden Inner'
                sh.o2 = sh.Outer(inner=sh.Inner(x=5.0))

                sh // 'Override outer scalar only'
                sh.o3 = sh.Outer(scale=4.0)

                sh // 'Plain outer struct without defaults stays uninitialized'
                sh.plain = sh.PlainOuter()
                sh.i = sh.Inner(y=9.0)
                sh.plain.inner = sh.i
                sh.plain.scale = 2.0

                sh.o1.inner.x = (
                    sh.o2.inner.x + sh.o3.scale + sh.plain.inner.y
                )
                sh.return_(sh.o1)

    @ctx_cls_hg
    def test_struct_defaults_in_uniform_buffer(self, ctx_cls):
        """Test that a defaulted struct can be declared in a uniform buffer."""
        with ctx_cls(dummy_entry_point=True) as sh:
            sh.struct('BSDF')(
                response=(sh.Float3, 0),
                throughput=(sh.Float3, 1),
            )
            with sh.uniform_buffer(
                name='cb',
                dx_register=0,
                vk_set=0,
                vk_binding=0,
            ):
                sh.uniform('g_bsdf', sh.BSDF)

    @ctx_cls_hgo
    def test_struct_defaults_errors(self, ctx_cls):
        """Test error handling for invalid struct defaults and constructor calls."""
        with ctx_cls(no_file=True) as sh:
            sh.struct('BSDF')(
                response=(sh.Float3, 0),
                throughput=(sh.Float3, 1),
            )
            sh.struct('Material')(
                albedo=sh.Float3,
                roughness=(sh.Float, 0.5),
            )
            sh.struct('Plain')(
                x=sh.Float,
                y=sh.Float,
            )

            # Invalid tuple lengths in struct definition
            with pytest.raises(ValueError, match=r'\(dtype, default\) pair'):
                sh.struct('BadShort')(a=(sh.Float,))
            with pytest.raises(ValueError, match=r'\(dtype, default\) pair'):
                sh.struct('BadLong')(a=(sh.Float, 1.0, 2.0))

            # Invalid default value types in struct definition
            with pytest.raises(TypeError):
                sh.struct('BadIntDefault')(a=(sh.Int, 1.5))
            with pytest.raises(TypeError):
                sh.struct('BadBoolDefault')(a=(sh.Float, True))
            with pytest.raises(TypeError):
                sh.struct('BadNoneDefault')(a=(sh.Float, None))

            with sh.function('errTest')():
                # Partial-default struct: omitting required member raises TypeError
                with pytest.raises(TypeError, match="missing member 'albedo'"):
                    sh.Material()
                with pytest.raises(TypeError, match="missing member 'albedo'"):
                    sh.Material(roughness=0.2)

                # Unknown member raises TypeError
                with pytest.raises(TypeError, match="unknown members"):
                    sh.BSDF(bogus=1.0)

                # No-default struct: zero args is uninitialized declaration,
                # partial kwargs raises TypeError
                sh.p = sh.Plain()
                with pytest.raises(TypeError, match="missing member 'y'"):
                    sh.Plain(x=1.0)

                # Both positional expression and kwargs rejected
                with pytest.raises(TypeError, match="positional expression"):
                    sh.BSDF(None, response=0)

                # None kwarg value rejected
                with pytest.raises(TypeError):
                    sh.BSDF(response=None)

