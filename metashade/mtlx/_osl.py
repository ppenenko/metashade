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

import metashade.targets._rtsl.dtypes as rtsl
from metashade.targets.osl import dtypes as osl_dtypes

class Float2(rtsl.RawVector2):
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


class Float4(rtsl.RawVector4):
    '''
    OSL has no 4-component vector, so MaterialX's OSL includes define a
    ``vector4`` struct (``vector4.h``) with arithmetic operators and
    ``transform(matrix, vector4)``.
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


class _Matrix(rtsl._RawMatrixF):
    '''
    Base class for MaterialX OSL matrices.

    OSL only provides a row-major 4x4 ``matrix`` type, so MaterialX's OSL
    target represents both ``matrix33`` and ``matrix44`` as ``matrix``.
    For ``matrix33``, the 3x3 entries occupy the upper-left submatrix with
    zeros in row/column 3 and ``1.0`` at ``[3][3]``.  MaterialX's row-vector
    convention ``v * M`` maps directly to OSL's ``transform(M, v)``.
    '''
    _target_name = 'matrix'
    _element_type = osl_dtypes.Float

    @classmethod
    def _format_elements(cls, elements):
        expected = cls._dims[0] * cls._dims[1]
        if len(elements) != expected:
            raise ValueError(
                f'{cls.__name__} requires {expected} elements, '
                f'got {len(elements)}'
            )
        refs = []
        for element in elements:
            ref = osl_dtypes.Float._get_value_ref(element)
            if ref is None:
                raise TypeError(
                    f'Matrix element must be convertible to Float, '
                    f'got {type(element).__name__}'
                )
            refs.append(str(ref))
        if cls._dims == (3, 3):
            refs = [
                refs[0], refs[1], refs[2], '0.0',
                refs[3], refs[4], refs[5], '0.0',
                refs[6], refs[7], refs[8], '0.0',
                '0.0',   '0.0',   '0.0',   '1.0',
            ]
        return f'matrix({", ".join(refs)})'

    @staticmethod
    def _get_value_ref_static(concrete_cls, value):
        parent_result = super()._get_value_ref_static(concrete_cls, value)
        if parent_result is not None:
            return parent_result
        if (
            isinstance(value, collections.abc.Sequence)
            and not isinstance(value, str)
        ):
            return concrete_cls(concrete_cls._format_elements(value))
        return None

    def __init__(self, _ = None):
        element_ref = osl_dtypes.Float._get_value_ref(_)
        if element_ref is not None:
            super().__init__(f'matrix({element_ref})')
        else:
            super().__init__(_)

    def mul(self, rhs, result_type = None):
        if rhs.__class__._dim != self._dims[1]:
            raise ArithmeticError(
                'The number of columns in the matrix must be equal to '
                'the size of the vector'
            )
        out_type = result_type if result_type is not None else rhs.__class__
        return self._sh._instantiate_dtype(
            out_type,
            f'transform({self}, {rhs})'
        )


class Float3x3(_Matrix, rtsl.Float3x3):
    pass


class Float4x4(_Matrix, rtsl.Float4x4):
    pass
