# Copyright 2017 Pavlo Penenko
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

import inspect
import types
import re
import metashade.targets._base.dtypes as base_dtypes
import metashade.targets._base.generator as base
from . import arrays, context, dtypes, struct


def _format_constexpr_slug(value) -> str:
    """Format a validated constexpr Python value as a target-safe identifier slug."""
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, int):
        return f'neg{-value}' if value < 0 else str(value)
    if isinstance(value, float):
        s = str(value)
        if s.startswith('-'):
            s = 'neg' + s[1:]
        return s.replace('.', 'p').replace('-', 'm').replace('+', 'p')
    raise TypeError(
        f"Unsupported constexpr value type: '{type(value).__name__}'"
    )


def _mangle_specialization_name(base_name: str, ordered_bindings) -> str:
    """Generate a deterministic, GLSL/HLSL/OSL-safe mangled name.

    Uses single underscores between components to avoid consecutive
    underscores (``__``), which are reserved in GLSL.
    """
    parts = [base_name.rstrip('_') or base_name]
    for param_name, val in ordered_bindings:
        parts.append(f'{param_name}_{_format_constexpr_slug(val)}')
    return '_'.join(parts)


class Generator(base.Generator):
    def __init__(self, file_):
        super().__init__(file_)
        self._instantiations = {}

    def _format_struct_ctor(self, type_name, member_strs):
        """Format a struct constructor expression.

        GLSL uses constructor syntax: ``TypeName(val1, val2)``.
        HLSL overrides this to use aggregate initialization.
        """
        return f"{type_name}({', '.join(member_strs)})"

    def function(self, name : str, return_type = None, doc : str = None):
        return context.FunctionDecl(self, name, return_type, doc)

    def In(self, base_type, default=None, *, constexpr: bool = False, value=None):
        """Create an input parameter type for function signatures"""
        return context.In(
            base_type, default=default, constexpr=constexpr, value=value
        )

    def Out(self, base_type, *, constexpr: bool = False):
        """Create an output parameter type for function signatures"""
        return context.Out(base_type, constexpr=constexpr)

    def InOut(self, base_type, *, constexpr: bool = False):
        """Create an input-output parameter type for function signatures"""
        return context.InOut(base_type, constexpr=constexpr)

    def is_constexpr(self, value) -> bool:
        """Return True if ``value`` is known at shader generation time."""
        return isinstance(value, (dtypes.ConstValue, bool, int, float))

    def constexpr(self, condition) -> bool:
        """Evaluate a generation-time condition as a Python ``bool``.

        Raises ``TypeError`` if ``condition`` is a runtime Metashade value.
        """
        if isinstance(condition, dtypes.ConstValue):
            return bool(condition.value)
        if isinstance(condition, (bool, int, float)):
            return bool(condition)
        raise TypeError(
            f"sh.constexpr() requires a compile-time value, "
            f"got '{type(condition).__name__}'"
        )

    def __setattr__(self, name, value):
        if (
            not name.startswith('_')
            and not isinstance(value, self._DtypeFactory)
        ):
            lvalue = getattr(self, name, None)
            if isinstance(lvalue, dtypes.ConstValue):
                raise TypeError(
                    f"Cannot assign to constexpr symbol '{name}'"
                )
            if (
                isinstance(value, dtypes.ConstValue)
                and not isinstance(lvalue, base_dtypes.BaseType)
            ):
                value = value._to_runtime()
        super().__setattr__(name, value)

    def struct(self, name, emit=True):
        return struct.StructDef(self, name, emit=emit)
    
    def array(self, element_type, dims):
        element_type = element_type._get_dtype()
        array_class_name = f"Array_{element_type.__name__}_{dims}"
        array_class = getattr(self, array_class_name, None)
        if array_class is None:
            array_class = type(
                array_class_name,
                (arrays.ArrayBase,),
                {
                    "_sh": self,
                    "_element_type": element_type,
                    "_dims": dims
                }
            )
            self._set_global(array_class_name, array_class)
        return array_class

    def include(self, file_path : str):
        if self._is_suppressed:
            return
        self._emit(f'#include "{file_path}"\n')

    def if_(self, condition):
        return context.If(self, condition)
    
    def else_(self):
        return context.Else(self)

    def for_(self, **kwargs):
        return context.For(self, **kwargs)

    def block(self):
        """Bare ``{ ... }`` block for narrowing variable lifetimes."""
        return context._Block(self)
    
    def _single_line_comment(self, comment):
        self._emit_indent()
        self._emit(f'// {comment}\n')

    def _resolve_annotation(self, annotation: str):
        text = annotation.strip()
        # Bracket syntax for direction-only wrappers: 'In[Float]', 'Out[Float]', 'InOut[Float]'
        bracket_match = re.match(r'^(In|Out|InOut)\[([^\[\],]+)\]$', text)
        if bracket_match:
            qualifier_str, inner_type_name = bracket_match.groups()
            inner_type = getattr(self, inner_type_name.strip())
            return getattr(self, qualifier_str)(inner_type)

        # Call syntax for flat parameter qualifiers (valid Python syntax):
        # 'In(Bool, constexpr=True)', 'Out(Float, constexpr=False)', etc.
        call_match = re.match(r'^(In|Out|InOut)\((.+)\)$', text)
        if call_match:
            qualifier_str, args_str = call_match.groups()
            parts = [part.strip() for part in args_str.split(',')]
            inner_type = getattr(self, parts[0])
            flags = {}
            for flag_expr in parts[1:]:
                if '=' not in flag_expr:
                    raise ValueError(
                        f"Invalid parameter qualifier '{flag_expr}' in "
                        f"annotation '{annotation}'; expected 'key=value'"
                    )
                key, raw_val = (s.strip() for s in flag_expr.split('=', 1))
                if key == 'constexpr':
                    if raw_val == 'True':
                        flags['constexpr'] = True
                    elif raw_val == 'False':
                        flags['constexpr'] = False
                    else:
                        raise ValueError(
                            f"Invalid value '{raw_val}' for 'constexpr' in "
                            f"annotation '{annotation}'; expected True or False"
                        )
                else:
                    raise ValueError(
                        f"Unknown parameter qualifier '{key}' in "
                        f"annotation '{annotation}'"
                    )
            return getattr(self, qualifier_str)(inner_type, **flags)

        return getattr(self, text)

    def _resolve_param(self, param: inspect.Parameter):
        """Resolve a function parameter to a Param instance."""
        annotation = param.annotation
        if annotation is inspect.Parameter.empty:
            raise ValueError(f"Parameter '{param.name}' has no type annotation")
        
        # Resolve the dtype from string annotation
        resolved = self._resolve_annotation(annotation)
        
        # Check if there's a default value
        if param.default is not inspect.Parameter.empty:
            if isinstance(resolved, context.In):
                resolved.default = param.default
                return resolved
            if isinstance(resolved, context.Param):
                raise ValueError(
                    f"Parameter '{param.name}' cannot have"
                    f" a default value; defaults are only"
                    f" supported for input parameters"
                )
            # Plain dtype with default - create In with default
            return context.In(resolved, default=param.default)

        # No default - return as-is
        return resolved

    def _instantiate_func(self, py_func, name=None, **constexpr_bindings):
        base_name = py_func.__name__
        sig = inspect.signature(py_func)
        
        # Get return type
        return_annotation = sig.return_annotation
        if return_annotation is inspect.Signature.empty or return_annotation == 'None':
            return_type = type(None)
        else:
            return_type = self._resolve_annotation(return_annotation)

        # Build param definitions, skipping 'sh' parameter
        param_defs = {}
        for param_name, param in sig.parameters.items():
            if param_name == 'sh':
                continue
            param_defs[param_name] = self._resolve_param(param)

        # Validate and bind any provided constexpr specialization arguments
        for bind_name, bind_val in constexpr_bindings.items():
            if bind_name not in param_defs:
                raise TypeError(
                    f"Unknown parameter '{bind_name}' for '{base_name}'"
                )
            param_def = param_defs[bind_name]
            if not (isinstance(param_def, context.Param) and param_def.constexpr):
                raise TypeError(
                    f"Parameter '{bind_name}' of '{base_name}' is not "
                    f"a constexpr parameter"
                )
            param_def.value = dtypes.ConstValue.validate_value(
                param_def.dtype_factory, bind_val, param_name=bind_name
            )

        # Order bound constexpr parameters deterministically by signature order
        ordered_bindings = [
            (pname, pdef.value)
            for pname, pdef in param_defs.items()
            if isinstance(pdef, context.Param) and pdef.is_bound
        ]

        if name is not None:
            target_name = name
        elif ordered_bindings:
            target_name = _mangle_specialization_name(
                base_name, ordered_bindings
            )
        else:
            target_name = base_name

        binding_key = tuple(
            (pname, type(val), val) for pname, val in ordered_bindings
        )
        existing = self._instantiations.get(target_name)
        if existing is not None and existing == (py_func, binding_key):
            return self._globals[target_name]

        func_decl = context.FunctionDecl(
            self, target_name, return_type, py_func.__doc__
        )
        with func_decl._init_param_defs(**param_defs):
            # Get parameter instances (ConstValue for bound constexpr params,
            # runtime BaseType for unbound/runtime params)
            params = {pname: getattr(self, pname) for pname in param_defs.keys()}
            # Generate the function body by calling the Python function
            py_func(sh=self, **params)

        self._instantiations[target_name] = (py_func, binding_key)
        return self._globals[target_name]

    def instantiate(self, py_obj, name: str = None, **constexpr_bindings):
        if isinstance(py_obj, types.FunctionType):
            return self._instantiate_func(
                py_obj, name=name, **constexpr_bindings
            )
        elif isinstance(py_obj, types.ModuleType):
            if name is not None or constexpr_bindings:
                raise TypeError(
                    "Explicit name and constexpr bindings are only supported "
                    "when instantiating a single function"
                )
            for func in py_obj._metashade_exports.values():
                self._instantiate_func(func)
