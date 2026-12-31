# Copyright 2024 Pavlo Penenko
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

import collections.abc
import numbers
import metashade.targets._clike.dtypes as clike
import metashade.targets._rtsl.dtypes as rtsl
from . import _intrinsics


class Float(_intrinsics.FloatIntrinsicsMixin, rtsl.Float):
    pass

class Int(rtsl.Int):
    pass

class Bool(rtsl.Bool):
    pass

class _RawVector(rtsl._RawVector):
    def __init__(self, _ = None):
        element_ref = self.__class__._element_type._get_value_ref(_)

        super().__init__(
            f'{self.__class__._target_name}({element_ref})'
            if element_ref is not None else _
        )

class _RawVectorF(_intrinsics.FloatIntrinsicsMixin, _RawVector):
    _element_type = Float

    def normalize(self):
        return self._sh._instantiate_dtype(
            self.__class__,
            f'normalize({self})'
        )

    def length(self):
        return self._sh._instantiate_dtype(
            self.__class__._element_type,
            f'length({self})'
        )

    def reflect(self, rhs):
        return self._sh._instantiate_dtype(
            self.__class__,
            f'reflect({self}, {rhs})'
        )

class _RawVectorI(_RawVector):
    _element_type = Int

class Float2(_RawVectorF, rtsl.RawVector2):
    _target_name = 'vec2'

class Float3(_RawVectorF, rtsl.RawVector3):
    _target_name = 'vec3'

class Float4(_RawVectorF, rtsl.RawVector4):
    _target_name = 'vec4'

    def __init__(self, _ = None, xyz = None, w = None):
        # TODO: share the implementation with HLSL?
        if xyz is None:
            if w is not None:
                raise RuntimeError('Conflicting arguments')

            super().__init__(_)
        else:
            if _ is not None:
                raise RuntimeError('Conflicting arguments')

            xyz = Float3._get_value_ref(xyz)
            if xyz is None:
                raise RuntimeError('"xyz" must be convertible to Float3')

            if not isinstance(w, numbers.Number):
                raise RuntimeError('"w" must be a scalar number')

            expression = '{dtype}({xyz}, {w})'.format(
                dtype = self.__class__._target_name,
                xyz = xyz,
                w = w
            )
            super().__init__(expression)

class Int2(_RawVectorI, rtsl.RawVector2):
    _target_name = 'ivec2'

class Int3(_RawVectorI, rtsl.RawVector3):
    _target_name = 'ivec3'

class Int4(_RawVectorI, rtsl.RawVector4):
    _target_name = 'ivec4'

# TODO: share the below implementations with HLSL?
class Vector4f(rtsl.Vector4, Float4):
    pass

class Vector2f(rtsl.Vector2, Float2):
    pass

class Vector3f(rtsl.Vector3, Float3):
    pass

class Point2f(rtsl.Point2, Float2):
    pass

class Point3f(rtsl.Point3, Float3):
    pass

class RgbF(rtsl.RgbF, Float3):
    _swizzle_str = 'rgb'

class RgbaF(rtsl.RgbaF, Float4):
    _swizzle_str = 'rgba'

    def __init__(self, _ = None, rgb = None, a = None):
        if ( isinstance(rgb, Float3) and not isinstance(rgb, RgbF) ):
            raise RuntimeError('"rgb" must be convertible to RgbF')

        super().__init__(_ = _, xyz = rgb, w = a)


class _RawMatrixF(rtsl._RawMatrixF):
    _element_type = Float

    @staticmethod
    def _format_elements(concrete_cls, elements):
        expected = concrete_cls._dims[0] * concrete_cls._dims[1]
        if len(elements) != expected:
            raise ValueError(
                f'{concrete_cls.__name__} requires {expected} elements, '
                f'got {len(elements)}'
            )
        refs = []
        for element in elements:
            ref = Float._get_value_ref(element)
            if ref is None:
                raise TypeError(
                    f'Matrix element must be convertible to Float, '
                    f'got {type(element).__name__}'
                )
            refs.append(str(ref))
        return f'{concrete_cls._target_name}({", ".join(refs)})'

    @staticmethod
    def _get_value_ref_static(concrete_cls, value):
        parent_result = super()._get_value_ref_static(concrete_cls, value)
        if parent_result is not None:
            return parent_result
        if (
            isinstance(value, collections.abc.Sequence)
            and not isinstance(value, str)
        ):
            return concrete_cls(
                _RawMatrixF._format_elements(concrete_cls, value)
            )
        return None

    def __init__(self, _ = None):
        element_ref = Float._get_value_ref(_)
        if element_ref is not None:
            super().__init__(f'{self.__class__._target_name}({element_ref})')
        else:
            super().__init__(_)

    def mul(self, rhs, result_type = None):
        if rhs.__class__._dim != self._dims[1]:
            raise ArithmeticError(
                'The number of columns in the matrix must be equal to '
                'the size of the vector'
            )
        out_type = result_type if result_type is not None else rhs.__class__
        result = self._sh._instantiate_dtype(
            out_type,
            clike.ArithmeticType._format_binary_operator(self, rhs, '*')
        )
        result._expr_type = clike.ExprType.ARITHMETIC
        return result


class Float3x3(_RawMatrixF, rtsl.Float3x3):
    _target_name = 'mat3'


class Float4x4(_RawMatrixF, rtsl.Float4x4):
    _target_name = 'mat4'
