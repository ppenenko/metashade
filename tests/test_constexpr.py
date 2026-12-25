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

from metashade.modules import export
from metashade.util.testing import ctx_cls_hgo, OslTestContext


@export
def eval_surface(
    sh,
    base_color: 'Float3',
    ior: 'Float',
    thin_walled: 'In(Bool, constexpr=True)' = False,
    closure_type: 'In(Int, constexpr=True)' = 0,
) -> 'Float3':
    """Dual-mode surface evaluator modeled after thin_walled + closure_type."""
    sh.result = sh.Float3(0.0)
    with sh.if_(closure_type == 0):
        # Reflection
        sh.result = base_color
    with sh.else_():
        with sh.if_(closure_type == 1):
            # Transmission: thin-walled vs thick-walled
            with sh.if_(thin_walled):
                sh.result = base_color * sh.Float(0.75)
            with sh.else_():
                sh.f0 = (ior - 1.0) / (ior + 1.0)
                sh.result = base_color * (sh.Float(1.0) - sh.f0 * sh.f0)
        with sh.else_():
            # Indirect
            sh.result = base_color * sh.Float(0.5)
    sh.return_(sh.result)


@export
def scale_and_bias(
    sh,
    x: 'Float',
    scale: 'In(Float, constexpr=True)' = 1.0,
    invert: 'In(Bool, constexpr=True)' = False,
) -> 'Float':
    """Dual-mode function exercising In(Float, constexpr=True) folding and ~invert."""
    sh.gain = scale * 2.0 + 0.5
    sh.res = sh.gain * x
    with sh.if_(~invert):
        sh.return_(sh.res)
    with sh.else_():
        sh.return_(-sh.res)


class TestConstExprSpecialization:
    """Dual-mode specialization across HLSL, GLSL, and OSL."""

    @ctx_cls_hgo
    def test_constexpr_unbound(self, ctx_cls):
        """Unbound ConstExpr parameters emit normal runtime params and branches."""
        ctx = ctx_cls()
        with ctx as sh:
            fn = sh.instantiate(eval_surface)
            assert fn is sh.eval_surface

            with sh.entry_point('main')():
                sh.c = sh.Float3(0.5)
                sh.r0 = sh.eval_surface(base_color=sh.c, ior=sh.Float(1.5))
                sh.r1 = fn(
                    base_color=sh.c,
                    ior=sh.Float(1.5),
                    thin_walled=sh.Bool(True),
                    closure_type=sh.Int(1),
                )

    @ctx_cls_hgo
    def test_constexpr_specialized_multi(self, ctx_cls):
        """Multiple specializations coexist cleanly with zero dead branches."""
        ctx = ctx_cls()
        with ctx as sh:
            fn_reflect = sh.instantiate(
                eval_surface, thin_walled=False, closure_type=0
            )
            fn_trans_thin = sh.instantiate(
                eval_surface, thin_walled=True, closure_type=1
            )
            fn_trans_thick = sh.instantiate(
                eval_surface, thin_walled=False, closure_type=1
            )
            # Partial specialization: only thin_walled bound, closure_type runtime
            fn_partial = sh.instantiate(eval_surface, thin_walled=True)
            # Explicit target name
            fn_indirect = sh.instantiate(
                eval_surface, name='eval_indirect_custom', closure_type=2
            )

            # Duplicate specialization (even with reordered kwargs) memoizes
            fn_trans_thin_dup = sh.instantiate(
                eval_surface, closure_type=1, thin_walled=True
            )
            assert fn_trans_thin_dup is fn_trans_thin

            with sh.entry_point('main')():
                sh.c = sh.Float3(0.5)
                sh.ior = sh.Float(1.5)
                sh.r0 = fn_reflect(base_color=sh.c, ior=sh.ior)
                sh.r1 = fn_trans_thin(base_color=sh.c, ior=sh.ior)
                sh.r2 = fn_trans_thick(base_color=sh.c, ior=sh.ior)
                sh.r3 = fn_partial(
                    base_color=sh.c, ior=sh.ior, closure_type=sh.Int(1)
                )
                sh.r4 = fn_indirect(
                    base_color=sh.c, ior=sh.ior, thin_walled=sh.Bool(False)
                )

    @ctx_cls_hgo
    def test_constexpr_float_and_function_context(self, ctx_cls):
        """In[Float, constexpr=True] folding and sh.In(..., constexpr=True) inside sh.function()."""
        ctx = ctx_cls()
        with ctx as sh:
            sh.instantiate(scale_and_bias)
            fn_spec = sh.instantiate(scale_and_bias, scale=1.5, invert=True)

            # Direct sh.function() usage with bound and unbound constexpr In
            with sh.function('direct_bound', sh.Float)(
                x=sh.Float,
                flag=sh.In(sh.Bool, constexpr=True, value=True),
            ):
                with sh.if_(sh.flag):
                    sh.return_(sh.x * 2.0)
                with sh.else_():
                    sh.return_(sh.x)

            with sh.function('direct_unbound', sh.Float)(
                x=sh.Float,
                flag=sh.In(sh.Bool, constexpr=True),
            ):
                with sh.if_(sh.flag):
                    sh.return_(sh.x * 2.0)
                with sh.else_():
                    sh.return_(sh.x)

            with sh.entry_point('main')():
                sh.a = sh.scale_and_bias(x=sh.Float(2.0))
                sh.b = fn_spec(x=sh.Float(2.0))
                sh.c = sh.direct_bound(x=sh.Float(3.0))
                sh.d = sh.direct_unbound(x=sh.Float(3.0), flag=sh.Bool(False))


class TestConstExprControlFlow:
    """Nested static/runtime if_/else_, dead-branch isolation, and #include suppression."""

    @ctx_cls_hgo
    def test_constexpr_nested_if_else(self, ctx_cls):
        """Nested combinations of static and runtime if_/else_ fold cleanly."""
        ctx = ctx_cls()
        with ctx as sh:
            with sh.function('nested_mix', sh.Float)(
                x=sh.Float,
                rt_flag=sh.Bool,
                outer_const=sh.In(sh.Bool, constexpr=True, value=True),
                dead_const=sh.In(sh.Bool, constexpr=True, value=False),
            ):
                sh.acc = sh.Float(0.0)

                # Static True outer with runtime inner if_/else_
                with sh.if_(sh.outer_const):
                    with sh.if_(sh.rt_flag):
                        sh.acc += sh.x
                    with sh.else_():
                        sh.acc -= sh.x
                with sh.else_():
                    # Dead branch: include, locals, assignments, nested blocks
                    sh.include('nonexistent_dead_branch_header.h')
                    sh.dead_tmp = sh.Float(99.0)
                    sh.acc = sh.dead_tmp
                    with sh.if_(sh.rt_flag):
                        sh.acc += 1.0
                    with sh.else_():
                        sh.acc -= 1.0

                # Dead-branch local must not leak into enclosing scope
                with pytest.raises(AttributeError, match="Undeclared symbol: 'dead_tmp'"):
                    _ = sh.dead_tmp

                # Runtime outer with static False inner / taken else_
                with sh.if_(sh.rt_flag):
                    with sh.if_(sh.dead_const):
                        sh.include('another_dead_header.h')
                        sh.dead_inner = sh.Int(42)
                        with sh.for_(i=4):
                            sh.acc += sh.Float(1.0)
                        with sh.block():
                            sh.acc = sh.Float(0.0)
                    with sh.else_():
                        sh.acc += sh.Float(10.0)

                with pytest.raises(AttributeError, match="Undeclared symbol: 'dead_inner'"):
                    _ = sh.dead_inner

                # Reusing a dead-branch variable name with a different type works
                sh.dead_tmp = sh.Int(1)
                with sh.if_(sh.dead_tmp == 1):
                    sh.acc += sh.Float(1.0)

                sh.return_(sh.acc)

            with sh.entry_point('main')():
                sh.v = sh.nested_mix(x=sh.Float(1.0), rt_flag=sh.Bool(True))

    @ctx_cls_hgo
    def test_else_without_if_raises(self, ctx_cls):
        """else_() without a preceding if_() raises RuntimeError."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('bad_else', sh.Float)(x=sh.Float):
                with pytest.raises(RuntimeError, match="else_\\(\\) without"):
                    with sh.else_():
                        sh.return_(sh.x)

    @ctx_cls_hgo
    def test_if_rejects_non_bool_constvalue(self, ctx_cls):
        """Passing a non-Bool ConstValue directly to sh.if_() raises TypeError."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('bad_cond', sh.Float)(
                x=sh.Float,
                mode=sh.In(sh.Int, constexpr=True, value=1),
            ):
                with pytest.raises(TypeError, match="ConstValue\\(Int\\)"):
                    with sh.if_(sh.mode):
                        sh.return_(sh.x)


class TestConstExprPythonicHelpers:
    """Explicit Pythonic sh.is_constexpr() and sh.constexpr() helpers."""

    @ctx_cls_hgo
    def test_constexpr_pythonic_helpers(self, ctx_cls):
        """Pythonic if sh.is_constexpr() / sh.constexpr() skips inactive code."""
        executed_branches = []

        def structural_dispatch(
            sh,
            x: 'Float',
            use_fast: 'In(Bool, constexpr=True)' = False,
        ) -> 'Float':
            if sh.is_constexpr(use_fast):
                if sh.constexpr(use_fast):
                    executed_branches.append('fast')
                    sh.return_(x * 2.0)
                else:
                    executed_branches.append('slow')
                    sh.return_(x * x + 1.0)
            else:
                executed_branches.append('runtime')
                with sh.if_(use_fast):
                    sh.return_(x * 2.0)
                with sh.else_():
                    sh.return_(x * x + 1.0)

        ctx = ctx_cls()
        with ctx as sh:
            fn_fast = sh.instantiate(structural_dispatch, use_fast=True)
            fn_slow = sh.instantiate(structural_dispatch, use_fast=False)
            fn_rt = sh.instantiate(structural_dispatch)

            assert executed_branches == ['fast', 'slow', 'runtime']

            with sh.entry_point('main')():
                sh.a = fn_fast(x=sh.Float(3.0))
                sh.b = fn_slow(x=sh.Float(3.0))
                sh.c = fn_rt(x=sh.Float(3.0), use_fast=sh.Bool(True))

    @ctx_cls_hgo
    def test_is_constexpr_and_constexpr_semantics(self, ctx_cls):
        """Verify is_constexpr, constexpr, and ConstValue.__bool__ behavior."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('check_helpers')(
                rt_b=sh.Bool,
                rt_i=sh.Int,
                rt_f=sh.Float,
                ce_b=sh.In(sh.Bool, constexpr=True, value=True),
                ce_i=sh.In(sh.Int, constexpr=True, value=2),
                ce_f=sh.In(sh.Float, constexpr=True, value=0.0),
            ):
                # is_constexpr
                assert sh.is_constexpr(sh.ce_b) is True
                assert sh.is_constexpr(sh.ce_i) is True
                assert sh.is_constexpr(sh.ce_f) is True
                assert sh.is_constexpr(True) is True
                assert sh.is_constexpr(0) is True
                assert sh.is_constexpr(1.5) is True

                assert sh.is_constexpr(sh.rt_b) is False
                assert sh.is_constexpr(sh.rt_i) is False
                assert sh.is_constexpr(sh.rt_f) is False
                assert sh.is_constexpr(sh.rt_f > 0.0) is False

                # constexpr
                assert sh.constexpr(sh.ce_b) is True
                assert sh.constexpr(~sh.ce_b) is False
                assert sh.constexpr(sh.ce_i) is True
                assert sh.constexpr(sh.ce_i == 2) is True
                assert sh.constexpr(sh.ce_i == 3) is False
                assert sh.constexpr(sh.ce_f) is False
                assert sh.constexpr(True) is True
                assert sh.constexpr(False) is False
                assert sh.constexpr(1) is True
                assert sh.constexpr(0.0) is False

                # Runtime values raise TypeError in sh.constexpr()
                with pytest.raises(TypeError, match="compile-time value"):
                    sh.constexpr(sh.rt_b)
                with pytest.raises(TypeError, match="compile-time value"):
                    sh.constexpr(sh.rt_i)
                with pytest.raises(TypeError, match="compile-time value"):
                    sh.constexpr(sh.rt_f > 0.0)

                # Direct Python truthiness on ConstValue raises TypeError
                with pytest.raises(TypeError, match="Cannot convert ConstValue"):
                    bool(sh.ce_b)
                with pytest.raises(TypeError, match="Cannot convert ConstValue"):
                    if sh.ce_b:
                        pass


class TestConstValueOperations:
    """Compile-time folding and runtime lowering for ConstValue."""

    @ctx_cls_hgo
    def test_constvalue_folding_and_mixed_ops(self, ctx_cls):
        """Arithmetic and comparisons fold at compile time or lower cleanly."""
        with ctx_cls(no_file=True) as sh:
            with sh.function('ops_test', sh.Float)(
                x=sh.Float,
                n=sh.Int,
                v=sh.Float3,
                ce_b=sh.In(sh.Bool, constexpr=True, value=True),
                ce_i=sh.In(sh.Int, constexpr=True, value=6),
                ce_f=sh.In(sh.Float, constexpr=True, value=2.5),
            ):
                # Compile-time arithmetic folding
                assert (sh.ce_i + 4).value == 10
                assert (4 + sh.ce_i).value == 10
                assert (sh.ce_i - 2).value == 4
                assert (10 - sh.ce_i).value == 4
                assert (sh.ce_i * 3).value == 18
                assert (3 * sh.ce_i).value == 18
                assert (sh.ce_i / 2).value == 3
                assert ((-sh.ce_i - 1) / 2).value == -3  # C-style truncation
                assert (+sh.ce_i).value == 6

                assert (sh.ce_f + 1.5).value == 4.0
                assert (1.5 + sh.ce_f).value == 4.0
                assert (sh.ce_f * 2).value == 5.0
                assert (5.0 / sh.ce_f).value == 2.0
                assert (-sh.ce_f).value == -2.5

                # Compile-time comparisons
                assert (sh.ce_i == 6).value is True
                assert (6 == sh.ce_i).value is True
                assert (sh.ce_i != 5).value is True
                assert (sh.ce_i < 10).value is True
                assert (2 < sh.ce_i).value is True
                assert (sh.ce_i >= 6).value is True
                assert (sh.ce_f <= 2.5).value is True
                assert (sh.ce_b == True).value is True
                assert (sh.ce_b != False).value is True
                assert (~sh.ce_b).value is False

                # Mixed compile-time + runtime lowers cleanly
                assert str(sh.ce_f + sh.x) == '2.5 + x'
                assert str(sh.x + sh.ce_f) == 'x + 2.5'
                assert str(sh.ce_i + sh.n) == '6 + n'
                assert str(sh.n == sh.ce_i) == 'n == 6'
                assert str(sh.ce_i == sh.n) == '6 == n'
                assert str(sh.ce_f * sh.v) == '2.5 * v'
                assert str(sh.v * sh.ce_f) == 'v * 2.5'
                assert str(sh.v / sh.ce_f) == 'v / 2.5'

                # Target-specific Bool literal string
                expected_true = '1' if ctx_cls is OslTestContext else 'true'
                assert str(sh.ce_b) == expected_true

                # Assigning ConstValue to new and existing shader locals
                sh.local_f = sh.ce_f
                sh.local_f = sh.ce_f + 1.0
                sh.local_v = sh.v
                sh.local_v *= sh.ce_f

                # Cannot mutate a bound constexpr parameter
                with pytest.raises(TypeError, match="Cannot assign to constexpr"):
                    sh.ce_f = sh.Float(1.0)

                # Type strictness
                with pytest.raises(TypeError):
                    _ = sh.ce_b + 1
                with pytest.raises(TypeError):
                    _ = sh.ce_b < True
                with pytest.raises(TypeError):
                    _ = sh.ce_i + 1.5
                with pytest.raises(TypeError):
                    _ = sh.ce_i == True
                with pytest.raises(TypeError):
                    _ = sh.ce_f == True
                with pytest.raises(TypeError):
                    _ = sh.ce_i + sh.ce_f

                sh.return_(sh.ce_f)


class TestConstExprValidationErrors:
    """Validation errors for invalid constexpr parameter qualifiers and bindings."""

    @ctx_cls_hgo
    def test_bind_non_constexpr_param_raises(self, ctx_cls):
        """Binding a non-constexpr parameter raises TypeError."""
        def fn(
            sh,
            x: 'Float',
            y: 'In(Float, constexpr=False)',
            flag: 'In(Bool, constexpr=True)',
        ) -> 'Float':
            sh.return_(x + y)

        with ctx_cls(no_file=True) as sh:
            with pytest.raises(TypeError, match="not a constexpr parameter"):
                sh.instantiate(fn, x=1.0)
            with pytest.raises(TypeError, match="not a constexpr parameter"):
                sh.instantiate(fn, y=1.0)

    @ctx_cls_hgo
    def test_flat_wrapper_qualifiers_and_errors(self, ctx_cls):
        """Verify flat constexpr flag on In/Out/InOut and annotation validation."""
        def fn_runtime_wrappers(
            sh,
            a: 'In[Float]',
            b: 'Out(Float, constexpr=False)',
            c: 'InOut(Float, constexpr=False)',
        ):
            b._ = a + c

        with ctx_cls(no_file=True) as sh:
            sh.instantiate(fn_runtime_wrappers)
            assert not hasattr(sh, 'ConstExpr')

            # Binding value without constexpr=True raises ValueError
            with pytest.raises(ValueError, match="pass constexpr=True"):
                sh.In(sh.Bool, value=True)

            # Out/InOut accept constexpr=False, reject constexpr=True cleanly
            assert sh.Out(sh.Float, constexpr=False).constexpr is False
            assert sh.InOut(sh.Float, constexpr=False).constexpr is False
            with pytest.raises(NotImplementedError, match="Out parameters"):
                sh.Out(sh.Float, constexpr=True)
            with pytest.raises(NotImplementedError, match="InOut parameters"):
                sh.InOut(sh.Float, constexpr=True)

            # String annotations enforce the same rules
            def fn_bad_out(sh, o: 'Out(Float, constexpr=True)'):
                pass

            def fn_bad_flag(sh, x: 'In(Bool, bogus=True)'):
                pass

            def fn_bad_bool(sh, x: 'In(Bool, constexpr=1)'):
                pass

            with pytest.raises(NotImplementedError, match="Out parameters"):
                sh.instantiate(fn_bad_out)
            with pytest.raises(ValueError, match="Unknown parameter qualifier"):
                sh.instantiate(fn_bad_flag)
            with pytest.raises(ValueError, match="expected True or False"):
                sh.instantiate(fn_bad_bool)

    @ctx_cls_hgo
    def test_bind_unknown_param_raises(self, ctx_cls):
        """Binding an unknown parameter name raises TypeError."""
        def fn(sh, x: 'Float', flag: 'In(Bool, constexpr=True)') -> 'Float':
            sh.return_(x)

        with ctx_cls(no_file=True) as sh:
            with pytest.raises(TypeError, match="Unknown parameter 'bogus'"):
                sh.instantiate(fn, bogus=True)

    @ctx_cls_hgo
    def test_bind_wrong_value_types_raise(self, ctx_cls):
        """Binding values of the wrong Python type raises TypeError."""
        def fn(
            sh,
            b: 'In(Bool, constexpr=True)',
            i: 'In(Int, constexpr=True)',
            f: 'In(Float, constexpr=True)',
        ) -> 'Float':
            sh.return_(sh.Float(0.0))

        with ctx_cls(no_file=True) as sh:
            # Bool rejects int, float, runtime Bool
            with pytest.raises(TypeError, match="expects 'bool'"):
                sh.instantiate(fn, b=1)
            with pytest.raises(TypeError, match="expects 'bool'"):
                sh.instantiate(fn, b=1.0)
            with pytest.raises(TypeError, match="expects 'bool'"):
                sh.instantiate(fn, b=sh.Bool(True))

            # Int rejects bool, float
            with pytest.raises(TypeError, match="expects 'int'"):
                sh.instantiate(fn, i=True)
            with pytest.raises(TypeError, match="expects 'int'"):
                sh.instantiate(fn, i=1.5)

            # Float rejects bool, str
            with pytest.raises(TypeError, match="expects 'float' or 'int'"):
                sh.instantiate(fn, f=True)
            with pytest.raises(TypeError, match="expects 'float' or 'int'"):
                sh.instantiate(fn, f='1.0')

    @ctx_cls_hgo
    def test_unsupported_constexpr_dtype_raises(self, ctx_cls):
        """Binding a constexpr parameter with an unsupported dtype raises TypeError."""
        def fn(sh, v: 'In(Float3, constexpr=True)') -> 'Float3':
            sh.return_(v)

        with ctx_cls(no_file=True) as sh:
            with pytest.raises(TypeError, match="does not support dtype"):
                sh.instantiate(fn, v=(1.0, 2.0, 3.0))

    @ctx_cls_hgo
    def test_module_instantiate_rejects_bindings(self, ctx_cls):
        """Passing constexpr bindings or name for module instantiation raises TypeError."""
        import _exports

        with ctx_cls(no_file=True) as sh:
            with pytest.raises(TypeError, match="single function"):
                sh.instantiate(_exports, flag=True)
            with pytest.raises(TypeError, match="single function"):
                sh.instantiate(_exports, name='custom')

    @ctx_cls_hgo
    def test_explicit_name_collision_raises(self, ctx_cls):
        """Reusing an explicit target name for different bindings raises AttributeError."""
        def fn(sh, x: 'Float', flag: 'In(Bool, constexpr=True)') -> 'Float':
            sh.return_(x)

        with ctx_cls(no_file=True) as sh:
            sh.instantiate(fn, name='same_name', flag=True)
            with pytest.raises(AttributeError, match="can't redefine"):
                sh.instantiate(fn, name='same_name', flag=False)
