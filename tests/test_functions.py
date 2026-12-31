# Copyright 2022 Pavlo Penenko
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
from metashade.util.testing import ctx_cls_hg, ctx_cls_hgo, HlslTestContext
from metashade.targets._clike.context import In, Out, InOut

class TestFunctions:
    def _generate_add_func(self, sh, decl_only = False):
        func = sh.function('add', sh.Float4)(a = sh.Float4, b = sh.Float4)

        # Test that we don't leak the scope created for the parameters
        assert getattr(sh, 'a', None) is None

        if decl_only:
            func.declare()
        else:
            with func:
                sh.return_(sh.a + sh.b)

    def _generate_test_uniforms(self, sh):
        with sh.uniform_buffer(
            name = 'cb',
            dx_register = 0,
            vk_set = 0,
            vk_binding = 0
        ):
            sh.uniform('g_f4A', sh.Float4)
            sh.uniform('g_f4B', sh.Float4)
            sh.uniform('g_f3C', sh.Float3)

    def _generate_ps_main_decl(self, sh, ctx):
        if isinstance(ctx, HlslTestContext):
            with sh.ps_output('PsOut') as PsOut:
                PsOut.SV_Target('color', sh.Float4)
            return sh.entry_point(ctx._entry_point_name, sh.PsOut)()
        else:
            sh.out_f4Color = sh.stage_output(sh.Float4, location = 0)
            return sh.entry_point(ctx._entry_point_name)()

    def _generate_ps_main_def(self, sh, ctx):
        self._generate_test_uniforms(sh)

        with self._generate_ps_main_decl(sh, ctx):
            sh.c = sh.add(a = sh.g_f4A, b = sh.g_f4B)

            if isinstance(ctx, HlslTestContext):
                sh.result = sh.PsOut()
                sh.result.color = sh.c
                sh.return_(sh.result)
            else:
                sh.out_f4Color = sh.c

    @ctx_cls_hg
    def test_function_call(self, ctx_cls):
        ctx = ctx_cls()
        with ctx as sh:
            self._generate_add_func(sh)
            self._generate_ps_main_def(sh, ctx)

    @ctx_cls_hg
    def test_kwarg_reorder(self, ctx_cls):
        ctx = ctx_cls()
        with ctx as sh:
            self._generate_test_uniforms(sh)

            with sh.function('func', sh.Float4)(
                a = sh.Float4, c = sh.Float3
            ):
                sh.return_(sh.a + sh.Float4(xyz = sh.c, w = 1.0))

            with self._generate_ps_main_decl(sh, ctx):
                sh.c = sh.func(c = sh.g_f3C, a = sh.g_f4A)
                if isinstance(ctx, HlslTestContext):
                    sh.result = sh.PsOut()
                    sh.result.color = sh.c
                    sh.return_(sh.result)
                else:
                    sh.out_f4Color = sh.c

    def test_function_decl_call(self):
        # HLSL-only: DXIL lib_6_5 allows linking calls to bodyless declarations;
        # Vulkan GLSL SPIR-V requires definitions for called functions.
        ctx = HlslTestContext(as_lib = True)
        with ctx as sh:
            self._generate_add_func(sh, decl_only = True)
            self._generate_ps_main_def(sh, ctx)

    def test_included_function_call(self):
        # HLSL-only: GLSL #include requires GL_GOOGLE_include_directive support.
        ctx = HlslTestContext()
        with ctx as sh:
            sh.include('include/add.hlsl')
            self._generate_add_func(sh, decl_only = True)
            self._generate_ps_main_def(sh, ctx)

    @ctx_cls_hg
    def test_missing_arg(self, ctx_cls):
        with ctx_cls(no_file = True) as sh:
            self._generate_test_uniforms(sh)
            self._generate_add_func(sh)

            with pytest.raises(
                RuntimeError, 
                match = "Argument missing for parameter 'b'"
            ):
                sh.result.color = sh.add(a = sh.g_f4A)

    @ctx_cls_hg
    def test_default_args(self, ctx_cls):
        ctx = ctx_cls()
        with ctx as sh:
            self._generate_test_uniforms(sh)
            
            with sh.function('add_with_default', sh.Float4)(
                a = sh.Float4, 
                b = sh.In(sh.Float4, default=(1.0, 1.0, 1.0, 1.0))
            ):
                sh.return_(sh.a + sh.b)

            with self._generate_ps_main_decl(sh, ctx):
                # Call without second arg
                sh.c = sh.add_with_default(a = sh.g_f4A)
                # Call overriding second arg
                sh.c2 = sh.add_with_default(a = sh.g_f4A, b = sh.g_f4B)

                if isinstance(ctx, HlslTestContext):
                    sh.result = sh.PsOut()
                    sh.result.color = sh.c + sh.c2
                    sh.return_(sh.result)
                else:
                    sh.out_f4Color = sh.c + sh.c2

    @ctx_cls_hg
    def test_extra_arg(self, ctx_cls):
        with ctx_cls(no_file = True) as sh:
            self._generate_test_uniforms(sh)
            self._generate_add_func(sh)

            with pytest.raises(
                RuntimeError,
                match = "Arguments without matching parameters: 'c'"
            ):
                sh.result.color = sh.add(
                    a = sh.g_f4A, b = sh.g_f4B, c = sh.g_f3C
                )

    @ctx_cls_hg
    def test_extra_multi_args(self, ctx_cls):
        with ctx_cls(no_file = True) as sh:
            self._generate_test_uniforms(sh)
            self._generate_add_func(sh)

            with pytest.raises(
                RuntimeError,
                match = "Arguments without matching parameters: 'c', 'd'"
            ):
                sh.result.color = sh.add(
                    a = sh.g_f4A, b = sh.g_f4B, c = sh.g_f3C, d = sh.g_f3C
                )

    @ctx_cls_hg
    def test_arg_type_mismatch(self, ctx_cls):
        with ctx_cls(no_file = True) as sh:
            self._generate_test_uniforms(sh)
            self._generate_add_func(sh)
            
            with pytest.raises(
                RuntimeError,
                match = "Parameter 'b' type mismatch"
            ):
                sh.result.color = sh.add(a = sh.g_f4A, b = sh.g_f3C)

    @ctx_cls_hg
    def test_void_func_decl(self, ctx_cls):
        with ctx_cls(dummy_entry_point = True) as sh:
            sh.function('voidFuncA')(a = sh.Float4, b = sh.Float4).declare()
            sh.function('voidFuncB', type(None))(a = sh.Float4, b = sh.Float4).declare()
            sh.function('voidFuncC', None)(a = sh.Float4, b = sh.Float4).declare()

    @ctx_cls_hg
    def test_void_func_def(self, ctx_cls):
        with ctx_cls(dummy_entry_point = True) as sh:
            with sh.function('voidFunc')(a = sh.Float4, b = sh.Float4):
                sh.c = sh.a + sh.b
                sh.return_()

    def test_void_func_call(self):
        # HLSL-only test since clip is not supported in GLSL yet
        ctx = HlslTestContext()
        with ctx as sh:
            self._generate_test_uniforms(sh)

            # Define a void function that calls the clip intrinsic
            with sh.function('clipValue', None)(value = sh.Float):
                sh.value.clip()
                sh.return_()

            with self._generate_ps_main_decl(sh, ctx):
                # Call the void function - this tests Function.__call__
                # for void returns
                sh.clipValue(value = sh.g_f4A.x)
                
                sh.result = sh.PsOut()
                sh.result.color = sh.g_f4B
                sh.return_(sh.result)

    @ctx_cls_hg
    def test_func_no_args(self, ctx_cls):
        ctx = ctx_cls()
        with ctx as sh:
            self._generate_test_uniforms(sh)

            sh.function('getA0', sh.Float4)().declare()
            sh.function('getA1', sh.Float4).declare()

            with sh.function('getA2', sh.Float4)():
                sh.return_(sh.g_f4A)

            with sh.function('getA3', sh.Float4):
                sh.return_(sh.g_f4A)

            with self._generate_ps_main_decl(sh, ctx):
                if isinstance(ctx, HlslTestContext):
                    sh.result = sh.PsOut()
                    sh.result.color = sh.getA2() + sh.getA3()
                    sh.return_(sh.result)
                else:
                    sh.out_f4Color = sh.getA2() + sh.getA3()

    @ctx_cls_hg  
    def test_func_out_param(self, ctx_cls):
        ctx = ctx_cls()
        with ctx as sh:
            self._generate_test_uniforms(sh)
            
            # Define function with output parameter using 'with' pattern
            with sh.function('addOutParam', None)(
                a = sh.Float4, b = sh.Float4, c = sh.Out(sh.Float4)
            ):
                sh.c = sh.a + sh.b
                sh.return_()

            with self._generate_ps_main_decl(sh, ctx):
                sh.result_color = sh.Float4()
                sh.addOutParam(
                    a = sh.g_f4A, b = sh.g_f4B, c = sh.result_color
                )

                if isinstance(ctx, HlslTestContext):
                    sh.result = sh.PsOut()
                    sh.result.color = sh.result_color
                    sh.return_(sh.result)
                else:
                    sh.out_f4Color = sh.result_color

    @ctx_cls_hg  
    def test_func_inout_param(self, ctx_cls):
        ctx = ctx_cls()
        with ctx as sh:
            self._generate_test_uniforms(sh)
            
            # Define function with inout parameter using 'with' pattern
            with sh.function('modifyInOut', None)(
                value = sh.InOut(sh.Float4)
            ):
                sh.value = sh.value + sh.value  # Double the value
                sh.return_()

            with self._generate_ps_main_decl(sh, ctx):
                sh.test_value = sh.g_f4A
                sh.modifyInOut(value = sh.test_value)

                if isinstance(ctx, HlslTestContext):
                    sh.result = sh.PsOut()
                    sh.result.color = sh.test_value
                    sh.return_(sh.result)
                else:
                    sh.out_f4Color = sh.test_value

    @ctx_cls_hg
    def test_function_reflection(self, ctx_cls):
        '''Test that we can reflect on function metadata after registration.'''
        with ctx_cls(no_file=True) as sh:
            # Define a function with various parameter types
            sh.function('testFunc', sh.Float4)(
                in_param = sh.Float4,
                out_param = sh.Out(sh.Float3),
                inout_param = sh.InOut(sh.Float2)
            ).declare()
            
            # Retrieve the function from the generator
            func = sh.testFunc
            
            # Verify function name
            assert func._name == 'testFunc'
            
            # Verify return type
            assert func._return_dtype_factory == sh.Float4
            
            # Verify parameter definitions
            assert len(func._param_defs) == 3
            
            # Check 'in_param' parameter (plain dtype becomes implicit In)
            assert 'in_param' in func._param_defs
            param = func._param_defs['in_param']
            assert param.dtype_factory == sh.Float4
            assert isinstance(param, In)
            
            # Check 'out_param' parameter
            assert 'out_param' in func._param_defs
            param = func._param_defs['out_param']
            assert param.dtype_factory == sh.Float3
            assert isinstance(param, Out)
            
            # Check 'inout_param' parameter
            assert 'inout_param' in func._param_defs
            param = func._param_defs['inout_param']
            assert param.dtype_factory == sh.Float2
            assert isinstance(param, InOut)

    @ctx_cls_hg
    def test_void_function_reflection(self, ctx_cls):
        '''Test reflection on void functions.'''
        with ctx_cls(no_file=True) as sh:
            # Define a void function
            sh.function('voidFunc', None)(
                a = sh.Float4,
                b = sh.Float4
            ).declare()
            
            # Retrieve and verify
            func = sh.voidFunc
            assert func._name == 'voidFunc'
            assert func._return_dtype_factory is None
            assert len(func._param_defs) == 2
            
            # Verify parameters
            assert 'a' in func._param_defs
            assert 'b' in func._param_defs
            assert func._param_defs['a'].dtype_factory == sh.Float4
            assert func._param_defs['b'].dtype_factory == sh.Float4

    @ctx_cls_hg
    def test_function_declare_no_emit(self, ctx_cls):
        '''Test declare(emit=False) registers without emitting prototype.'''
        ctx = ctx_cls()
        with ctx as sh:
            self._generate_test_uniforms(sh)

            # Write an external function definition directly
            if isinstance(ctx, HlslTestContext):
                sh._emit('float4 externalAdd(float4 a, float4 b) { return a + b; }\n\n')
            else:
                sh._emit('vec4 externalAdd(vec4 a, vec4 b) { return a + b; }\n\n')

            # Declare without emitting prototype
            sh.function('externalAdd', sh.Float4)(
                a=sh.Float4, b=sh.Float4
            ).declare(emit=False)

            # Function should be registered and callable
            assert hasattr(sh, 'externalAdd')

            with self._generate_ps_main_decl(sh, ctx):
                sh.c = sh.externalAdd(a=sh.g_f4A, b=sh.g_f4B)

                if isinstance(ctx, HlslTestContext):
                    sh.result = sh.PsOut()
                    sh.result.color = sh.c
                    sh.return_(sh.result)
                else:
                    sh.out_f4Color = sh.c

    @ctx_cls_hgo
    def test_positional_args(self, ctx_cls):
        '''Test positional, mixed positional+keyword, and default arguments.'''
        ctx = ctx_cls()
        with ctx as sh:
            with sh.function('madd', sh.Float)(
                a = sh.Float,
                b = sh.Float,
                c = sh.In(sh.Float, default = 1.0)
            ):
                sh.return_(sh.a * sh.b + sh.c)

            with sh.function('scale_out', None)(
                x = sh.Float,
                out_val = sh.Out(sh.Float)
            ):
                sh.out_val = sh.x * 2.0

            with sh.entry_point(ctx._entry_point_name)():
                sh.a = sh.Float(1.0)
                sh.b = sh.Float(2.0)
                sh.c = sh.Float(3.0)

                # All positional
                sh.r0 = sh.madd(sh.a, sh.b, sh.c)
                # Mixed positional and keyword
                sh.r1 = sh.madd(sh.a, b = sh.b, c = sh.c)
                # Mixed positional and reordered keywords
                sh.r2 = sh.madd(sh.a, c = sh.c, b = sh.b)
                # Positional with omitted default
                sh.r3 = sh.madd(sh.a, sh.b)
                # Positional with Python literals
                sh.r4 = sh.madd(2.0, 3.0)
                # Void function with positional Out argument
                sh.out_v = sh.Float(0.0)
                sh.scale_out(sh.r0, sh.out_v)

    @ctx_cls_hgo
    def test_positional_args_errors(self, ctx_cls):
        '''Test error handling for invalid positional argument calls.'''
        with ctx_cls(no_file = True) as sh:
            with sh.function('add_f', sh.Float)(a = sh.Float, b = sh.Float):
                sh.return_(sh.a + sh.b)

            with sh.function('zero_f', sh.Float)():
                sh.return_(sh.Float(0.0))

            with sh.function('default_f', sh.Float)(
                a = sh.Float,
                b = sh.In(sh.Float, default = 1.0)
            ):
                sh.return_(sh.a + sh.b)

            with sh.entry_point('main')():
                sh.x = sh.Float(1.0)
                sh.y = sh.Float(2.0)
                sh.z = sh.Float(3.0)
                sh.v = sh.Float3((1.0, 2.0, 3.0))

                with pytest.raises(
                    TypeError,
                    match = r"add_f\(\) takes at most 2 positional argument\(s\), but 3 were given"
                ):
                    sh.add_f(sh.x, sh.y, sh.z)

                with pytest.raises(
                    TypeError,
                    match = r"zero_f\(\) takes at most 0 positional argument\(s\), but 1 were given"
                ):
                    sh.zero_f(sh.x)

                with pytest.raises(
                    TypeError,
                    match = r"add_f\(\) got multiple values for argument 'a'"
                ):
                    sh.add_f(sh.x, a = sh.y)

                with pytest.raises(
                    TypeError,
                    match = r"add_f\(\) got multiple values for argument 'b'"
                ):
                    sh.add_f(sh.x, sh.y, b = sh.z)

                with pytest.raises(
                    RuntimeError,
                    match = "Argument missing for parameter 'b'"
                ):
                    sh.add_f(sh.x)

                with pytest.raises(
                    RuntimeError,
                    match = "Arguments without matching parameters: 'c'"
                ):
                    sh.add_f(sh.x, sh.y, c = sh.z)

                with pytest.raises(
                    RuntimeError,
                    match = "Parameter 'b' type mismatch"
                ):
                    sh.add_f(sh.x, sh.v)

                with pytest.raises(
                    RuntimeError,
                    match = "Parameter 'b' type mismatch"
                ):
                    sh.default_f(sh.x, None)
