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
import math
import types
import re
import metashade.targets._base.dtypes as base_dtypes
import metashade.targets._base.generator as base
from . import arrays, context, struct


def _split_top_level_commas(text: str) -> list[str]:
    parts = []
    depth = 0
    start = 0
    for idx, ch in enumerate(text):
        if ch == '[':
            depth += 1
        elif ch == ']':
            depth -= 1
        elif ch == ',' and depth == 0:
            parts.append(text[start:idx].strip())
            start = idx + 1
    parts.append(text[start:].strip())
    return parts


class Generator(base.Generator):
    _supports_multidim_arrays = True
    _supports_array_literal_expr = False
    _supports_array_copy_init = True

    def _format_struct_ctor(self, type_name, member_strs):
        """Format a struct constructor expression.

        GLSL uses constructor syntax: ``TypeName(val1, val2)``.
        HLSL and OSL override this to use aggregate initialization.
        """
        return f"{type_name}({', '.join(member_strs)})"

    def _validate_array_dims(self, dims):
        pass

    def _validate_array_element_type(self, element_type):
        pass

    def _format_array_decl(self, element_type_name, identifier, dims):
        """Format an array variable or parameter declaration.

        On targets without native multi-dimensional array support (such as
        OSL and GLSL < 430), multi-dimensional arrays are emulated as a
        flattened 1D array of size ``prod(dims)``.
        """
        if len(dims) > 1 and not self._supports_multidim_arrays:
            dims = (math.prod(dims),)
        dims_str = ''.join(f'[{dim}]' for dim in dims)
        return f'{element_type_name} {identifier}{dims_str}'

    def _format_array_init(self, element_type_name, dims, element_strs):
        """Format an array initializer expression.

        HLSL, OSL, and MSL use aggregate brace initialization ``{a, b}``.
        GLSL overrides this to use constructor syntax ``T[N](a, b)`` so it is
        portable across GLSL 400 (MaterialX) and GLSL 450+.
        """
        return '{' + ', '.join(element_strs) + '}'

    def function(self, name : str, return_type = None, doc : str = None):
        return context.FunctionDecl(self, name, return_type, doc)

    def In(self, base_type, default=None):
        """Create an input parameter type for function signatures"""
        return context.In(base_type, default=default)

    def Out(self, base_type):
        """Create an output parameter type for function signatures"""
        return context.Out(base_type)

    def InOut(self, base_type):
        """Create an input-output parameter type for function signatures"""
        return context.InOut(base_type)

    def struct(self, name, emit=True):
        return struct.StructDef(self, name, emit=emit)

    def array(self, element_type, dims):
        if not hasattr(element_type, '_get_dtype'):
            raise TypeError(
                f"Array element type must be a Metashade dtype, "
                f"got '{type(element_type).__name__}'"
            )
        element_type = element_type._get_dtype()
        if not (
            isinstance(element_type, type)
            and issubclass(element_type, base_dtypes.BaseType)
        ):
            raise TypeError(
                f"Array element type must be a Metashade dtype, "
                f"got '{element_type}'"
            )

        dims = arrays.normalize_dims(dims)

        # Flatten nested array(array(T, N), M) -> array(T, (M, N))
        if issubclass(element_type, arrays.ArrayBase):
            dims = dims + element_type._dims
            element_type = element_type._element_type

        self._validate_array_dims(dims)
        self._validate_array_element_type(element_type)

        dims_suffix = 'x'.join(str(d) for d in dims)
        array_class_name = f"Array_{element_type.__name__}_{dims_suffix}"
        array_class = getattr(self, array_class_name, None)
        if array_class is None:
            array_class = arrays.create_array(
                element_type,
                dims,
                sh=self,
                class_name=array_class_name
            )
            self._set_global(array_class_name, array_class)
        return array_class

    def include(self, file_path : str):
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
        annotation = annotation.strip()
        match = re.match(r'^(Out|InOut)\[(.+)\]$', annotation)
        if match:
            qualifier_str, inner_type_name = match.groups()
            inner_type = self._resolve_annotation(inner_type_name)
            if qualifier_str == 'Out':
                return self.Out(inner_type)
            else:
                return self.InOut(inner_type)

        array_match = re.match(r'^Array\[(.+)\]$', annotation)
        if array_match:
            parts = _split_top_level_commas(array_match.group(1))
            if len(parts) < 2:
                raise ValueError(
                    f"Invalid Array annotation '{annotation}': "
                    "expected 'Array[ElementType, dim0, ...]'"
                )
            elem_type = self._resolve_annotation(parts[0])
            try:
                dims = tuple(int(p) for p in parts[1:])
            except ValueError as err:
                raise ValueError(
                    f"Invalid Array dimension in annotation '{annotation}'"
                ) from err
            return self.array(elem_type, dims)

        return getattr(self, annotation)

    def _resolve_param(self, param: inspect.Parameter):
        """Resolve a function parameter to a Param instance."""
        annotation = param.annotation
        if annotation is inspect.Parameter.empty:
            raise ValueError(f"Parameter '{param.name}' has no type annotation")
        
        # Resolve the dtype from string annotation
        resolved = self._resolve_annotation(annotation)
        
        # Check if there's a default value
        if param.default is not inspect.Parameter.empty:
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

    def _instantiate_func(self, py_func):
        name = py_func.__name__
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
        
        func_decl = context.FunctionDecl(
            self, name, return_type, py_func.__doc__
        )
        with func_decl._init_param_defs(**param_defs):
            # Get parameter instances from the function declaration's scope
            params = {pname: getattr(self, pname) for pname in param_defs.keys()}
            # Generate the function body by calling the Python function
            py_func(sh=self, **params)

    def instantiate(self, py_obj):
        if isinstance(py_obj, types.FunctionType):
            self._instantiate_func(py_obj)
        elif isinstance(py_obj, types.ModuleType):
            for func in py_obj._metashade_exports.values():
                self._instantiate_func(func)
