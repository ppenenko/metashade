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

import metashade.targets._rtsl.dtypes as rtsl
from metashade.targets.osl import _intrinsics as osl_intrinsics
from metashade.targets.osl import dtypes as osl_dtypes


class _MtlxOslVector(osl_intrinsics.FloatIntrinsicsMixin):
    '''Shared vector intrinsics for MaterialX OSL struct vector types.'''

    def length(self):
        return self._sh._instantiate_dtype(
            self.__class__._element_type,
            f'length({self})'
        )

    def normalize(self):
        return self._sh._instantiate_dtype(
            self.__class__,
            f'normalize({self})'
        )


class Float2(_MtlxOslVector, rtsl.RawVector2):
    '''
    OSL has no 2-component vector, so MaterialX's OSL includes define a
    ``vector2`` struct (``float x; float y;``) and overload operators and
    stdosl functions for it (``genosl/include/vector2.h``).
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


class Float4(_MtlxOslVector, rtsl.RawVector4):
    '''
    OSL has no 4-component vector, so MaterialX's OSL includes define a
    ``vector4`` struct (``float x; float y; float z; float w;``) and overload
    operators and stdosl functions for it (``genosl/include/vector4.h``).
    '''
    _target_name = 'vector4'
    _element_type = osl_dtypes.Float

    @classmethod
    def _get_related_type(cls, dim : int):
        if dim != 1:
            raise AttributeError(
                f'vector4 has no {dim}-component swizzles, '
                'only x, y, z and w'
            )
        return cls._element_type


class RgbaF(osl_intrinsics.FloatIntrinsicsMixin, rtsl.RawVector4):
    '''
    OSL has no 4-component color, so MaterialX's OSL includes define a
    ``color4`` struct (``color rgb; float a;``) and overload operators and
    stdosl functions for it (``genosl/include/color4.h``).
    '''
    _target_name = 'color4'
    _element_type = osl_dtypes.Float
    _swizzle_str = 'rgba'

    def __init__(self, _ = None, rgb = None, a = None):
        if rgb is not None or a is not None:
            if _ is not None:
                raise RuntimeError('Conflicting arguments')
            rgb_ref = osl_dtypes.RgbF._get_value_ref(rgb)
            if rgb_ref is None:
                raise RuntimeError('"rgb" must be convertible to RgbF')
            a_ref = osl_dtypes.Float._get_value_ref(a)
            if a_ref is None:
                raise RuntimeError('"a" must be convertible to Float')
            super().__init__(f'{self.__class__._target_name}({rgb_ref}, {a_ref})')
        else:
            super().__init__(_)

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
                and not isinstance(el, bool)
                for el in value
            )
        ):
            r, g, b, a = (str(el) for el in value)
            return concrete_cls(f'color4(color({r}, {g}, {b}), {a})')
        return None

    def __getattr__(self, name):
        if name == 'rgb':
            result = self._sh._instantiate_dtype(
                osl_dtypes.RgbF,
                f'{self}.rgb'
            )
            if self._is_lvalue:
                result._is_lvalue = True
            return result
        if name == 'a':
            result = self._sh._instantiate_dtype(
                osl_dtypes.Float,
                f'{self}.a'
            )
            if self._is_lvalue:
                result._is_lvalue = True
            return result
        raise AttributeError(
            f"color4 has no member '{name}'; only 'rgb' and 'a' are defined"
        )

    def __setattr__(self, name, value):
        if name == 'rgb':
            lvalue = self._sh._instantiate_dtype(
                osl_dtypes.RgbF,
                f'{self}.rgb'
            )
            lvalue._assign(value)
        elif name == 'a':
            lvalue = self._sh._instantiate_dtype(
                osl_dtypes.Float,
                f'{self}.a'
            )
            lvalue._assign(value)
        else:
            object.__setattr__(self, name, value)
