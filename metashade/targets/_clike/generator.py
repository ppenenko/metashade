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

from __future__ import annotations

import inspect
import re
import types
from typing import NamedTuple
import metashade.targets._base.generator as base
from . import arrays, context, struct


class _ParsedDocstring(NamedTuple):
    doc: str | None
    param_docs: dict[str, str]
    return_doc: str | None


_ARGS_SECTIONS = frozenset({'Args', 'Arguments', 'Parameters', 'Params'})
_RETURNS_SECTIONS = frozenset({'Returns', 'Return'})
_SECTION_HEADERS = _ARGS_SECTIONS | _RETURNS_SECTIONS | frozenset({
    'Attributes', 'Example', 'Examples', 'Note', 'Notes', 'Raises',
    'Reference', 'References', 'See Also', 'Todo', 'Warning', 'Warnings',
    'Yields',
})
_ARG_ENTRY_RE = re.compile(r'^(\w+)(?:\s*\([^)]*\))?:\s*(.*)$')


def _join_wrapped_lines(lines: list[str]) -> str:
    """Join wrapped lines into paragraphs, collapsing single line breaks."""
    paragraphs: list[str] = []
    current: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped:
            current.append(stripped)
        elif current:
            paragraphs.append(' '.join(current))
            current = []
    if current:
        paragraphs.append(' '.join(current))
    return '\n\n'.join(paragraphs)


def _parse_docstring(docstring: str | None) -> _ParsedDocstring:
    """Parse a Google-style docstring into description, arg docs, and return doc."""
    if not docstring:
        return _ParsedDocstring(None, {}, None)

    cleaned = inspect.cleandoc(docstring)
    if not cleaned:
        return _ParsedDocstring(None, {}, None)

    lines = cleaned.splitlines()
    desc_lines: list[str] = []
    args_lines: list[str] = []
    returns_lines: list[str] = []

    section = 'desc'
    for line in lines:
        stripped = line.strip()
        is_unindented = bool(stripped) and not line[0].isspace()
        if is_unindented and stripped.endswith(':'):
            header = stripped[:-1].strip()
            if header in _ARGS_SECTIONS:
                section = 'args'
                continue
            if header in _RETURNS_SECTIONS:
                section = 'returns'
                continue
            if header in _SECTION_HEADERS:
                section = 'other'
                continue

        if is_unindented and section in ('args', 'returns'):
            section = 'other'

        if section == 'desc':
            desc_lines.append(line)
        elif section == 'args':
            args_lines.append(line)
        elif section == 'returns':
            returns_lines.append(line)

    doc_text = '\n'.join(desc_lines).strip()
    doc = doc_text or None

    param_docs: dict[str, str] = {}
    entry_indent: int | None = None
    current_param: str | None = None
    current_lines: list[str] = []

    def _flush_param():
        if current_param is not None:
            joined = _join_wrapped_lines(current_lines)
            if joined:
                param_docs[current_param] = joined

    for line in args_lines:
        stripped = line.strip()
        if not stripped:
            if current_param is not None:
                current_lines.append('')
            continue

        indent = len(line) - len(line.lstrip())
        if entry_indent is None:
            entry_indent = indent

        if indent <= entry_indent:
            match = _ARG_ENTRY_RE.match(stripped)
            if match is not None:
                _flush_param()
                current_param = match.group(1)
                first_line = match.group(2)
                current_lines = [first_line] if first_line else []
                continue

        if current_param is not None:
            current_lines.append(stripped)

    _flush_param()

    return_text = _join_wrapped_lines(returns_lines)
    return_doc = return_text or None

    return _ParsedDocstring(doc, param_docs, return_doc)


class Generator(base.Generator):
    def _format_struct_ctor(self, type_name, member_strs):
        """Format a struct constructor expression.

        GLSL uses constructor syntax: ``TypeName(val1, val2)``.
        HLSL overrides this to use aggregate initialization.
        """
        return f"{type_name}({', '.join(member_strs)})"

    def function(
        self,
        name: str,
        return_type=None,
        doc: str | None = None,
        return_doc: str | None = None,
    ):
        return context.FunctionDecl(
            self, name, return_type, doc=doc, return_doc=return_doc
        )

    def In(self, base_type, default=None, doc: str | None = None):
        """Create an input parameter type for function signatures"""
        return context.In(base_type, default=default, doc=doc)

    def Out(self, base_type, doc: str | None = None):
        """Create an output parameter type for function signatures"""
        return context.Out(base_type, doc=doc)

    def InOut(self, base_type, doc: str | None = None):
        """Create an input-output parameter type for function signatures"""
        return context.InOut(base_type, doc=doc)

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
        match = re.match(r'^(Out|InOut)\[(.+)\]$', annotation)
        if match:
            qualifier_str, inner_type_name = match.groups()
            inner_type = getattr(self, inner_type_name)
            if qualifier_str == 'Out':
                return self.Out(inner_type)
            else:
                return self.InOut(inner_type)

        return getattr(self, annotation)

    def _resolve_param(
        self, param: inspect.Parameter, doc: str | None = None
    ):
        """Resolve a function parameter to a Param instance."""
        annotation = param.annotation
        if annotation is inspect.Parameter.empty:
            raise ValueError(f"Parameter '{param.name}' has no type annotation")
        
        # Resolve the dtype from string annotation
        resolved = self._resolve_annotation(annotation)
        
        if isinstance(resolved, context.Param):
            if param.default is not inspect.Parameter.empty:
                raise ValueError(
                    f"Parameter '{param.name}' cannot have"
                    f" a default value; defaults are only"
                    f" supported for input parameters"
                )
            resolved.doc = doc
            return resolved

        default = (
            None if param.default is inspect.Parameter.empty
            else param.default
        )
        return self.In(resolved, default=default, doc=doc)

    def _instantiate_func(self, py_func):
        name = py_func.__name__
        sig = inspect.signature(py_func)
        
        # Get return type
        return_annotation = sig.return_annotation
        if return_annotation is inspect.Signature.empty or return_annotation == 'None':
            return_type = type(None)
        else:
            return_type = self._resolve_annotation(return_annotation)

        parsed_doc = _parse_docstring(py_func.__doc__)

        # Build param definitions, skipping 'sh' parameter
        param_defs = {}
        for param_name, param in sig.parameters.items():
            if param_name == 'sh':
                continue
            param_defs[param_name] = self._resolve_param(
                param, doc=parsed_doc.param_docs.get(param_name)
            )
        
        func_decl = context.FunctionDecl(
            self,
            name,
            return_type,
            doc=parsed_doc.doc,
            return_doc=parsed_doc.return_doc,
            comment=py_func.__doc__,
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
