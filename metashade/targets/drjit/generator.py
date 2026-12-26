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
Direct Python/Dr.Jit tracing generator for Metashade.
"""

import inspect
import re
import types

import drjit as dr
import metashade.targets._base.generator as base
from . import context, dtypes


def _resolve_backend(backend):
    """Resolve a Dr.Jit backend module from a module object or string name."""
    if backend is None:
        return dr.llvm if hasattr(dr, 'llvm') else dr.scalar
    if not isinstance(backend, str):
        return backend

    key = backend.strip().lower()
    if key == 'scalar':
        return dr.scalar
    if key == 'llvm':
        return dr.llvm
    if key in ('llvm_ad', 'llvm.ad'):
        return dr.llvm.ad
    if key == 'cuda':
        return dr.cuda
    if key in ('cuda_ad', 'cuda.ad'):
        return dr.cuda.ad
    if key == 'mitsuba':
        import mitsuba as mi
        return mi
    raise ValueError(f"Unknown Dr.Jit backend: '{backend}'")


class Generator(base.Generator):
    """
    Metashade generator that traces directly into live Dr.Jit arrays.

    Unlike C-like text codegen targets (HLSL, GLSL, OSL), this generator does
    not write source text to a file. Instead, it wraps live Dr.Jit types from
    the chosen ``backend`` (``dr.scalar``, ``dr.llvm``, ``dr.llvm.ad``,
    ``dr.cuda``, or active-variant ``mitsuba``) so standard Metashade shader
    functions execute directly through Dr.Jit's JIT compiler and AD engine.
    """

    class _DtypeFactory(base.Generator._DtypeFactory):
        def __call__(self, *args, **kwargs):
            return self._dtype(*args, _sh=self._sh, **kwargs)

    def __init__(self, backend=None):
        super().__init__(file_=None)
        self._backend = _resolve_backend(backend)
        self._frame_stack = []
        self._mask_stack = []
        self._register_dtypes(dtypes.__name__)

    @property
    def backend(self):
        """The active Dr.Jit array module (e.g. ``dr.llvm``, ``dr.scalar``)."""
        return self._backend

    def _push_frame(self, frame, body_scope):
        self._frame_stack.append(frame)
        self._push_context(frame)
        self._push_context(body_scope)

    def _pop_frame(self):
        self._pop_context()  # body_scope
        self._pop_context()  # frame
        self._frame_stack.pop()

    def _push_mask(self, cond):
        if self._mask_stack:
            combined = dtypes._mask_and(self._mask_stack[-1], cond)
        else:
            combined = cond
        self._mask_stack.append(combined)

    def _pop_mask(self):
        self._mask_stack.pop()

    def _active_mask(self):
        """Combined predicate mask for the current branch and early returns."""
        mask = self._mask_stack[-1] if self._mask_stack else None
        if self._frame_stack:
            not_ret = self._frame_stack[-1]._not_returned_mask()
            if not_ret is not None:
                mask = (
                    not_ret
                    if mask is None
                    else dtypes._mask_and(mask, not_ret)
                )
        return mask

    def _single_line_comment(self, comment):
        # Comments (``sh // "..."``) are no-ops during live Dr.Jit execution.
        pass

    def __setattr__(self, name, value):
        if name.startswith('_') or isinstance(value, self._DtypeFactory):
            object.__setattr__(self, name, value)
            return

        lvalue = getattr(self, name, None)
        if isinstance(lvalue, dtypes.DrJitValue):
            lvalue._assign(value)
            return

        if not self._context_stack:
            raise RuntimeError(
                f"Cannot define local variable '{name}' outside a scope"
            )

        if isinstance(value, dtypes.DrJitValue):
            local_val = value._clone()
        else:
            raise TypeError(
                f"Cannot assign non-Metashade value of type "
                f"'{type(value).__name__}' to local '{name}'"
            )

        local_val._bind(self, name)
        self._context_stack[-1]._locals[name] = local_val

    def function(self, name: str, return_type=None, doc: str = None):
        return context.FunctionDecl(self, name, return_type, doc)

    def In(self, base_type, default=None):
        return context.In(base_type, default=default)

    def Out(self, base_type):
        return context.Out(base_type)

    def InOut(self, base_type):
        return context.InOut(base_type)

    def if_(self, condition):
        return context.If(self, condition)

    def else_(self):
        return context.Else(self)

    def for_(self, **kwargs):
        return context.For(self, **kwargs)

    def block(self):
        return context.Block(self)

    def select(self, condition, true_val, false_val):
        """Explicit lane-wise selection: ``dr.select(condition, true_val, false_val)``."""
        cond = dtypes.Bool._coerce(condition, self._backend)
        target_cls = (
            true_val.__class__
            if isinstance(true_val, dtypes.DrJitValue)
            else false_val.__class__
        )
        t_val = target_cls._coerce(true_val, self._backend)
        f_val = target_cls._coerce(false_val, self._backend)
        return target_cls(dr.select(cond, t_val, f_val), _sh=self, _raw=True)

    def _resolve_annotation(self, annotation: str):
        match = re.match(r'^(Out|InOut)\[(.+)\]$', annotation)
        if match:
            qualifier_str, inner_type_name = match.groups()
            inner_type = getattr(self, inner_type_name)
            if qualifier_str == 'Out':
                return self.Out(inner_type)
            return self.InOut(inner_type)
        return getattr(self, annotation)

    def _resolve_param(self, param: inspect.Parameter):
        annotation = param.annotation
        if annotation is inspect.Parameter.empty:
            raise ValueError(f"Parameter '{param.name}' has no type annotation")

        resolved = self._resolve_annotation(annotation)

        if param.default is not inspect.Parameter.empty:
            if isinstance(resolved, context.Param):
                raise ValueError(
                    f"Parameter '{param.name}' cannot have a default value; "
                    "defaults are only supported for input parameters"
                )
            return context.In(resolved, default=param.default)

        if isinstance(resolved, context.Param):
            return resolved
        return context.In(resolved)

    def _build_function(self, py_func):
        name = py_func.__name__
        sig = inspect.signature(py_func)

        return_annotation = sig.return_annotation
        if (
            return_annotation is inspect.Signature.empty
            or return_annotation == 'None'
            or return_annotation is None
        ):
            return_type = None
        else:
            return_type = self._resolve_annotation(return_annotation)

        param_defs = {}
        for param_name, param in sig.parameters.items():
            if param_name == 'sh':
                continue
            param_defs[param_name] = self._resolve_param(param)

        return context.Function(
            sh=self,
            name=name,
            py_func=py_func,
            return_dtype_factory=return_type,
            param_defs=param_defs,
            doc=py_func.__doc__,
        )

    def _instantiate_func(self, py_func):
        fn = self._build_function(py_func)
        self._set_global(fn._name, fn)
        return fn

    def instantiate(self, py_obj):
        """
        Instantiate a Metashade Python function or module of ``@export``
        functions as callable Dr.Jit functions on this generator.
        """
        if isinstance(py_obj, types.FunctionType):
            return self._instantiate_func(py_obj)
        if isinstance(py_obj, types.ModuleType):
            return [
                self._instantiate_func(func)
                for func in py_obj._metashade_exports.values()
            ]
        raise TypeError(
            f"instantiate() expects a function or module, got "
            f"'{type(py_obj).__name__}'"
        )

    def call(self, py_func, **kwargs):
        """
        Directly invoke a Metashade Python function with the given arguments
        without permanently registering it as a global symbol.
        """
        fn = self._build_function(py_func)
        return fn(**kwargs)
