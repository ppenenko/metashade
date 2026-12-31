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
Data types defined by MaterialX's OSL includes rather than by OSL itself.
"""

import collections.abc
import numbers

import metashade.targets._clike.dtypes as clike
import metashade.targets._rtsl.dtypes as rtsl
from metashade.targets.osl import dtypes as osl_dtypes
from metashade.targets.osl import _intrinsics as osl_intrinsics


class Float2(osl_intrinsics.FloatIntrinsicsMixin, rtsl.RawVector2):
    '''
    OSL has no 2-component vector, so MaterialX's OSL includes define a
    ``vector2`` struct and overload the arithmetic operators for it.
    '''
    _target_name = 'vector2'
    _element_type = osl_dtypes.Float

    @classmethod
    def _get_related_type(cls, dim : int):
        if dim != 1:
            raise AttributeError(
                f'vector2 has no {dim}-component swizzles, only x and y'
            )
        return cls._element_type


class Float4(osl_intrinsics.FloatIntrinsicsMixin, rtsl.RawVector4):
    '''
    OSL has no 4-component vector, so MaterialX's OSL includes define a
    ``vector4`` struct (``{ float x; float y; float z; float w; }``) and
    overload arithmetic operators and math functions for it.
    '''
    _target_name = 'vector4'
    _element_type = osl_dtypes.Float

    @classmethod
    def _get_related_type(cls, dim : int):
        if dim != 1:
            raise AttributeError(
                f'vector4 has no {dim}-component swizzles, only x, y, z and w'
            )
        return cls._element_type


class RgbaF(osl_intrinsics.FloatIntrinsicsMixin, rtsl.RawVector4):
    '''
    MaterialX's OSL includes define ``color4`` as
    ``struct color4 { color rgb; float a; }`` with overloaded arithmetic
    operators and math functions.
    '''
    _target_name = 'color4'
    _element_type = osl_dtypes.Float
    _swizzle_str = 'rgba'

    def __init__(self, _ = None, rgb = None, a = None):
        if rgb is None:
            if a is not None:
                raise RuntimeError('Conflicting arguments')
            super().__init__(_)
        else:
            if _ is not None:
                raise RuntimeError('Conflicting arguments')
            rgb_ref = osl_dtypes.RgbF._get_value_ref(rgb)
            if rgb_ref is None:
                raise RuntimeError('"rgb" must be convertible to RgbF')
            a_ref = osl_dtypes.Float._get_value_ref(a)
            if a_ref is None:
                raise RuntimeError('"a" must be convertible to Float')
            super().__init__(f'color4({rgb_ref}, {a_ref})')

    @classmethod
    def _get_related_type(cls, dim : int):
        if dim != 1:
            raise AttributeError(
                'OSL color4 only supports .rgb and .a member access'
            )
        return cls._element_type

    @staticmethod
    def _get_value_ref_static(concrete_cls, value):
        if isinstance(value, concrete_cls):
            return value
        if (
            isinstance(value, collections.abc.Sequence)
            and not isinstance(value, str)
            and len(value) == 4
            and all(
                isinstance(el, (numbers.Number, concrete_cls._element_type))
                for el in value
            )
        ):
            r, g, b, a = value
            return concrete_cls(f'color4(color({r}, {g}, {b}), {a})')
        return None

    def __getattr__(self, name):
        obj_str = str(self)
        expr_type = getattr(self, '_expr_type', clike.ExprType.NONE)
        if expr_type in (clike.ExprType.ARITHMETIC, clike.ExprType.NEGATION):
            obj_str = f'({obj_str})'

        if name == 'rgb':
            result = self._sh._instantiate_dtype(
                osl_dtypes.RgbF, f'{obj_str}.rgb'
            )
        elif name == 'a':
            result = self._sh._instantiate_dtype(
                osl_dtypes.Float, f'{obj_str}.a'
            )
        else:
            raise AttributeError(
                f"OSL color4 has no member '{name}'; only 'rgb' and 'a'"
            )
        if self._is_lvalue:
            result._is_lvalue = True
        return result

    def __setattr__(self, name, value):
        if name == 'rgb':
            lvalue = self._sh._instantiate_dtype(
                osl_dtypes.RgbF, f'{self}.rgb'
            )
            lvalue._assign(value)
        elif name == 'a':
            lvalue = self._sh._instantiate_dtype(
                osl_dtypes.Float, f'{self}.a'
            )
            lvalue._assign(value)
        elif name in ('r', 'g', 'b', 'rgba'):
            raise AttributeError(
                f"OSL color4 has no member '{name}'; only 'rgb' and 'a'"
            )
        else:
            clike.ArithmeticType.__setattr__(self, name, value)

