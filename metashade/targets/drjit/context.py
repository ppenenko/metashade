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
Execution contexts, function frames, and predicated control flow for the
Metashade Dr.Jit target.
"""

import drjit as dr
import metashade.targets._base.context as base
from . import dtypes


class Param:
    """Base class for function parameter definitions."""

    _direction: str = 'in'

    def __init__(self, dtype_factory):
        self.dtype_factory = dtype_factory


class In(Param):
    """Input parameter supporting optional default values."""

    _direction = 'in'

    def __init__(self, dtype_factory, *, default=None):
        super().__init__(dtype_factory)
        self.default = default


class Out(Param):
    """Output parameter written back to the caller's lvalue."""

    _direction = 'out'


class InOut(Param):
    """Input-output parameter mutated in-place on the caller's lvalue."""

    _direction = 'inout'


class Scope(base.Scope):
    """Lexical scope storing local variables and last-if condition."""

    def __init__(self):
        super().__init__()
        self._last_if_cond = None


class FunctionFrame:
    """
    Active call frame for a Metashade function executing via Dr.Jit.

    Manages parameters, predicated ``return_`` handling, and active-lane
    masking so conditional early returns work across vectorized Dr.Jit lanes.
    """

    def __init__(self, sh, name, return_dtype_factory, parameters):
        self._sh = sh
        self._name = name
        self._return_dtype_factory = return_dtype_factory
        self._parameters = parameters
        self._return_value = None
        self._returned_mask = None

    def __getattr__(self, name):
        try:
            return self._parameters[name]
        except KeyError as exc:
            raise AttributeError(f"No parameter named '{name}'") from exc

    def _not_returned_mask(self):
        if self._returned_mask is None:
            return None
        return dtypes._mask_not(self._returned_mask)

    def return_(self, value=None):
        if self._return_dtype_factory is None:
            if value is not None:
                raise RuntimeError('Return value type mismatch')
            return

        dtype_cls = self._return_dtype_factory._get_dtype()
        if not isinstance(value, dtype_cls):
            raise RuntimeError(
                f"Return value type mismatch: expected '{dtype_cls.__name__}', "
                f"got '{type(value).__name__}'"
            )

        eff_mask = self._sh._active_mask()
        if eff_mask is None:
            self._return_value = value._clone()
            self._returned_mask = self._sh._backend.Bool(True)
        else:
            if self._return_value is None:
                self._return_value = value._clone()
            else:
                blended = dr.select(
                    eff_mask, value._value, self._return_value._value
                )
                self._return_value = dtype_cls(
                    blended, _sh=self._sh, _raw=True
                )
            if self._returned_mask is None:
                self._returned_mask = eff_mask
            else:
                self._returned_mask = dtypes._mask_or(
                    self._returned_mask, eff_mask
                )

    @property
    def result(self):
        return self._return_value


class Function:
    """
    Callable wrapper for a Python-authored Metashade function instantiated on
    a ``drjit.Generator``.

    Calling the function traces and executes the shader body directly on live
    Dr.Jit values (scalar, LLVM JIT, LLVM AD, CUDA, or Mitsuba variant arrays).
    """

    def __init__(
        self, sh, name, py_func, return_dtype_factory, param_defs, doc=None
    ):
        self._sh = sh
        self._name = name
        self._py_func = py_func
        self._return_dtype_factory = return_dtype_factory
        self._param_defs = dict(param_defs)
        self._doc = doc

    def _bind_param(self, param_name, param_def, kwargs, out_bindings):
        dtype_cls = param_def.dtype_factory._get_dtype()

        if isinstance(param_def, (Out, InOut)):
            if param_name not in kwargs:
                raise RuntimeError(
                    f"Argument missing for parameter '{param_name}'"
                )
            caller_arg = kwargs.pop(param_name)
            if not isinstance(caller_arg, dtype_cls) or not caller_arg._is_lvalue:
                kind = 'Out' if isinstance(param_def, Out) else 'InOut'
                raise RuntimeError(
                    f"{kind} parameter '{param_name}' requires an lvalue of "
                    f"type '{dtype_cls.__name__}'"
                )
            local_val = (
                param_def.dtype_factory()
                if isinstance(param_def, Out)
                else caller_arg._clone()
            )
            local_val._bind(self._sh, param_name)
            out_bindings.append((caller_arg, local_val))
            return local_val

        if param_name in kwargs:
            arg = kwargs.pop(param_name)
        elif isinstance(param_def, In) and param_def.default is not None:
            arg = param_def.default
        else:
            raise RuntimeError(
                f"Argument missing for parameter '{param_name}'"
            )

        wrapped = (
            arg._clone()
            if isinstance(arg, dtype_cls)
            else param_def.dtype_factory(arg)
        )
        wrapped._bind(self._sh, param_name)
        return wrapped

    def __call__(self, **kwargs):
        bound_params = {}
        out_bindings = []

        for param_name, param_def in self._param_defs.items():
            bound_params[param_name] = self._bind_param(
                param_name, param_def, kwargs, out_bindings
            )

        if kwargs:
            extra = ', '.join(f"'{k}'" for k in kwargs.keys())
            raise RuntimeError(
                f'Arguments without matching parameters: {extra}'
            )

        frame = FunctionFrame(
            sh=self._sh,
            name=self._name,
            return_dtype_factory=self._return_dtype_factory,
            parameters=bound_params,
        )
        body_scope = Scope()
        self._sh._push_frame(frame, body_scope)
        try:
            self._py_func(sh=self._sh, **bound_params)
        finally:
            self._sh._pop_frame()

        for caller_arg, local_val in out_bindings:
            caller_arg._assign(local_val)

        if self._return_dtype_factory is None:
            return None
        if frame.result is None:
            raise RuntimeError(
                f"Function '{self._name}' exited without calling sh.return_()"
            )
        return frame.result


class FunctionDecl:
    """
    Context manager for inline single-shot tracing via::

        with sh.function('add_two', sh.Float)(a=val_a, b=val_b) as fn:
            sh.return_(sh.a + sh.b)
        result = fn.result
    """

    def __init__(self, sh, name, return_type=None, doc=None):
        self._sh = sh
        self._name = name
        self._return_dtype_factory = (
            None
            if (return_type is None or return_type is type(None))
            else return_type
        )
        self._doc = doc
        self._param_values = {}
        self._frame = None

    def __call__(self, **kwargs):
        self._param_values = {}
        for param_name, spec in kwargs.items():
            if isinstance(spec, Param):
                val = spec.dtype_factory(
                    spec.default if isinstance(spec, In) else None
                )
            elif isinstance(spec, self._sh._DtypeFactory):
                val = spec()
            elif isinstance(spec, dtypes.DrJitValue):
                val = spec._clone()
            else:
                raise TypeError(
                    f"Parameter '{param_name}' in sh.function() must be a "
                    "Metashade dtype factory, Param, or live DrJitValue; "
                    "to define a reusable function, use sh.instantiate(py_func)."
                )
            val._bind(self._sh, param_name)
            self._param_values[param_name] = val
        return self

    def __enter__(self):
        self._frame = FunctionFrame(
            sh=self._sh,
            name=self._name,
            return_dtype_factory=self._return_dtype_factory,
            parameters=self._param_values,
        )
        self._sh._push_frame(self._frame, Scope())
        return self._frame

    def __exit__(self, exc_type, exc_value, traceback):
        self._sh._pop_frame()


class Block:
    """Lexical block scope (``with sh.block():``)."""

    def __init__(self, sh):
        self._sh = sh

    def __enter__(self):
        self._scope = Scope()
        self._sh._push_context(self._scope)
        return self._scope

    def __exit__(self, exc_type, exc_value, traceback):
        self._sh._pop_context()


class If:
    """
    Predicated conditional branch (``with sh.if_(cond):``).

    Instead of branching Python control flow (which fails on vectorized Dr.Jit
    masks), this pushes ``cond`` onto the generator's predicate stack so all
    assignments to outer-scope variables and ``sh.return_()`` calls blend
    active vs. inactive lanes via ``dr.select``.
    """

    def __init__(self, sh, condition):
        self._sh = sh
        self._cond = dtypes.Bool._coerce(condition, sh._backend)

    def __enter__(self):
        self._enclosing_scope = self._sh._context_stack[-1]
        self._sh._push_mask(self._cond)
        self._scope = Scope()
        self._sh._push_context(self._scope)
        return self._scope

    def __exit__(self, exc_type, exc_value, traceback):
        self._sh._pop_context()
        self._sh._pop_mask()
        self._enclosing_scope._last_if_cond = self._cond


class Else:
    """
    Predicated ``else`` branch (``with sh.else_():``) paired with the
    immediately preceding ``with sh.if_(cond):`` in the same scope.
    """

    def __init__(self, sh):
        self._sh = sh

    def __enter__(self):
        enclosing = self._sh._context_stack[-1]
        last_cond = getattr(enclosing, '_last_if_cond', None)
        if last_cond is None:
            raise RuntimeError('else_() without a preceding if_() in scope')
        enclosing._last_if_cond = None
        self._sh._push_mask(dtypes._mask_not(last_cond))
        self._scope = Scope()
        self._sh._push_context(self._scope)
        return self._scope

    def __exit__(self, exc_type, exc_value, traceback):
        self._sh._pop_context()
        self._sh._pop_mask()


class For:
    """Placeholder for ``sh.for_()`` explaining Python ``with`` limitations."""

    def __init__(self, sh, **kwargs):
        raise NotImplementedError(
            "Direct Python tracing in metashade.targets.drjit cannot re-execute "
            "a 'with sh.for_(...)' block across loop iterations because Python "
            "executes a 'with' body exactly once. Dynamic loops require either "
            "emitting Dr.Jit Python/dr.while_loop code or AST transformation."
        )
