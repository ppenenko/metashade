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

import metashade.targets._base.dtypes as base
import numbers
from enum import Enum, auto

class ExprType(Enum):
    """Expression type for determining when parentheses are needed."""
    NONE = auto()       # Simple term (variable, literal) - no wrapping
    ARITHMETIC = auto() # Compound expression (a + b) - wrap in binary ops
    NEGATION = auto()   # Negation result (-a) - wrap only when negating again

class BaseType(base.BaseType):
    @classmethod
    def _format_uniform_register(cls, register_idx : int) -> str:
        raise RuntimeError('Uniform registers not supported for {cls}')
    
    @staticmethod
    def _emit_semantic(sh, semantic):
        if semantic is not None:
            sh._emit(f' : {semantic}')

    @classmethod
    def _emit_register(cls, sh, register):
        if register is not None:
            sh._emit(f' : register({cls._format_uniform_register(register)})')

    @classmethod
    def _emit_qualifier(cls, sh, qualifier):
        """Emit a single parameter direction qualifier (e.g., 'out', 'inout')"""
        if qualifier:
            sh._emit(f'{qualifier} ')

    @classmethod
    def _emit_def(
        cls, sh, identifier,
        semantic = None,
        register : int = None,
        initializer = None,
        qualifier = None
    ):
        '''
        https://learn.microsoft.com/en-us/windows/win32/direct3dhlsl/dx-graphics-hlsl-variable-syntax
        '''
        cls._emit_qualifier(sh, qualifier)
        
        sh._emit(
            '{type_name} {identifier}'.format(
                type_name = cls._get_target_type_name(),
                identifier = identifier
            )
        )

        cls._emit_semantic(sh, semantic)
        cls._emit_register(sh, register)

        if initializer is not None:
            sh._emit(f' = {initializer}')

    def _define(
        self, sh, identifier,
        allow_init = True,
        semantic = None,
        register = None,
        qualifier = None
    ):
        self._bind(sh, identifier, allow_init)
        self.__class__._emit_def(
            sh, self._name,
            initializer = self._expression,
            semantic = semantic,
            register = register,
            qualifier = qualifier
        )

    def _assign(self, value):
        if value is self:
            return

        # Also check string representation for swizzle augmented assignments
        # where __iadd__ returns a different object with same target
        if isinstance(value, BaseType) and str(self) == str(value):
            return

        value_ref = self.__class__._get_value_ref(value)
        if value_ref is None:
            raise ArithmeticError('Type mismatch')

        self._sh._emit_indent()
        self._sh._emit( f'{self} = {value_ref};\n' )

    def _assign_op(self, value, op):
        value_ref = self.__class__._get_value_ref(value)
        if value_ref is None:
            raise ArithmeticError('Type mismatch')

        self._sh._emit(f'{self} {op}= {value_ref}')

    @classmethod
    def _get_target_type_name(cls):
        return cls._target_name

class ArithmeticType(BaseType):
    def __init__(self, _=None):
        super().__init__(_)
        self._expr_type = ExprType.NONE

    def _bind(self, sh, name, allow_init):
        super()._bind(sh, name, allow_init)
        self._expr_type = ExprType.NONE

    @staticmethod
    def _needs_parens_in_binary_op(operand) -> bool:
        """Check if operand needs parentheses in a binary operation."""
        expr_type = getattr(operand, '_expr_type', ExprType.NONE)
        return expr_type == ExprType.ARITHMETIC

    @staticmethod
    def _format_binary_operator(lhs : str, rhs : str, op : str) -> str:
        lhs_expr = str(lhs)
        if ArithmeticType._needs_parens_in_binary_op(lhs):
            lhs_expr = f'({lhs_expr})'

        rhs_expr = str(rhs)
        if ArithmeticType._needs_parens_in_binary_op(rhs):
            rhs_expr = f'({rhs_expr})'

        return f'{lhs_expr} {op} {rhs_expr}'

    def _rhs_binary_operator(self, rhs, op):
        rhs_ref = self.__class__._get_value_ref(rhs)
        if rhs_ref is None:
            return NotImplemented

        result = self._sh._instantiate_dtype(
            self.__class__,
            self.__class__._format_binary_operator(
                lhs = self,
                rhs = rhs_ref,
                op = op
            )
        )
        result._expr_type = ExprType.ARITHMETIC
        return result

    def _inplace_binary_operator(self, rhs, op):
        if not self._is_lvalue:
             raise RuntimeError("Can't modify an rvalue")
        self._sh._emit_indent()
        self._assign_op(rhs, op)
        self._sh._emit(';\n')
        return self

    def __add__(self, rhs):
        return self._rhs_binary_operator(rhs, '+')

    def __iadd__(self, rhs):
        return self._inplace_binary_operator(rhs, '+')

    def __sub__(self, rhs):
        return self._rhs_binary_operator(rhs, '-')

    def __isub__(self, rhs):
        return self._inplace_binary_operator(rhs, '-')

    def __mul__(self, rhs):
        return self._rhs_binary_operator(rhs, '*')

    def __imul__(self, rhs):
        return self._inplace_binary_operator(rhs, '*')

    def __div__(self, rhs):
        return self._rhs_binary_operator(rhs, '/')
    
    def __truediv__(self, rhs):
        return self._rhs_binary_operator(rhs, '/')

    def __itruediv__(self, rhs):
        return self._inplace_binary_operator(rhs, '/')
    
    def __neg__(self):
        val_str = str(self)
        expr_type = getattr(self, '_expr_type', ExprType.NONE)
        # Wrap if arithmetic expression OR if already a negation (avoid --a)
        if expr_type in (ExprType.ARITHMETIC, ExprType.NEGATION):
            val_str = f'({val_str})'
        result = self._sh._instantiate_dtype(self.__class__, f'-{val_str}')
        result._expr_type = ExprType.NEGATION
        return result

class Scalar(BaseType):
    @staticmethod
    def _get_value_ref_static(concrete_cls, value):
        if isinstance(value, bool):
            return None  # Reject: use Bool type explicitly
        return (str(value) if isinstance(value, numbers.Number)
            else super()._get_value_ref_static(concrete_cls, value)
        )

class _ScalarComparisons:
    """Scalar comparison operators returning Bool.

    Mixed into Float and Int only; vector comparisons (which would
    return bvecN / ivecN) are not yet supported.
    """

    def _comparison_operator(self, rhs, op):
        if isinstance(rhs, bool):
            raise TypeError(
                f"'{op}' not supported between "
                f"'{type(self).__name__}' and 'bool'"
            )
        rhs_ref = self.__class__._get_value_ref(rhs)
        if rhs_ref is None:
            raise TypeError(
                f"'{op}' not supported between "
                f"'{type(self).__name__}' and '{type(rhs).__name__}'"
            )

        return self._sh._instantiate_dtype(
            Bool,
            self.__class__._format_binary_operator(
                lhs=self, rhs=rhs_ref, op=op
            )
        )

    def __gt__(self, rhs):
        return self._comparison_operator(rhs, '>')

    def __lt__(self, rhs):
        return self._comparison_operator(rhs, '<')

    def __ge__(self, rhs):
        return self._comparison_operator(rhs, '>=')

    def __le__(self, rhs):
        return self._comparison_operator(rhs, '<=')

    def __eq__(self, rhs):
        return self._comparison_operator(rhs, '==')

    def __ne__(self, rhs):
        return self._comparison_operator(rhs, '!=')

    # Python sets __hash__ = None when __eq__ is overridden; restore it
    # so Float/Int instances stay usable in sets and dicts.
    __hash__ = object.__hash__

class _BitwiseMixin:
    """Bitwise operators for integer scalar and vector types."""

    def __and__(self, rhs):
        return self._rhs_binary_operator(rhs, '&')

    def __iand__(self, rhs):
        return self._inplace_binary_operator(rhs, '&')

    def __or__(self, rhs):
        return self._rhs_binary_operator(rhs, '|')

    def __ior__(self, rhs):
        return self._inplace_binary_operator(rhs, '|')

    def __xor__(self, rhs):
        return self._rhs_binary_operator(rhs, '^')

    def __ixor__(self, rhs):
        return self._inplace_binary_operator(rhs, '^')

    def __lshift__(self, rhs):
        return self._rhs_binary_operator(rhs, '<<')

    def __ilshift__(self, rhs):
        return self._inplace_binary_operator(rhs, '<<')

    def __rshift__(self, rhs):
        return self._rhs_binary_operator(rhs, '>>')

    def __irshift__(self, rhs):
        return self._inplace_binary_operator(rhs, '>>')

    def __invert__(self):
        val_str = str(self)
        expr_type = getattr(self, '_expr_type', ExprType.NONE)
        if expr_type in (ExprType.ARITHMETIC, ExprType.NEGATION):
            val_str = f'({val_str})'
        result = self._sh._instantiate_dtype(self.__class__, f'~{val_str}')
        result._expr_type = ExprType.NEGATION
        return result


def _get_numeric_shape(dtype_cls):
    """Return (kind, dim) for numeric scalar/vector dtypes, else None.

    Scalars return (target_name, None); vectors return (elem_target_name, dim).
    """
    if issubclass(dtype_cls, Scalar) and issubclass(dtype_cls, ArithmeticType):
        return (dtype_cls._target_name, None)
    elem_cls = getattr(dtype_cls, '_element_type', None)
    dim = getattr(dtype_cls, '_dim', None)
    if (
        elem_cls is not None
        and dim is not None
        and issubclass(elem_cls, ArithmeticType)
    ):
        return (elem_cls._target_name, dim)
    return None


def _resolve_cast_target(op_name, src_cls, target_dtype):
    """Validate and return (src_kind, target_cls, dst_kind) for a cast."""
    get_dtype = getattr(target_dtype, '_get_dtype', None)
    if get_dtype is None:
        raise TypeError(
            f"{op_name}() target must be a Metashade dtype, "
            f"got '{type(target_dtype).__name__}'"
        )
    target_cls = get_dtype()
    src_shape = _get_numeric_shape(src_cls)
    dst_shape = _get_numeric_shape(target_cls)
    if src_shape is None or dst_shape is None:
        raise TypeError(
            f"Cannot {op_name} '{src_cls.__name__}' to '{target_cls.__name__}'"
        )
    src_kind, src_dim = src_shape
    dst_kind, dst_dim = dst_shape
    if src_dim != dst_dim:
        raise TypeError(
            f"Cannot {op_name} '{src_cls.__name__}' to '{target_cls.__name__}': "
            "mismatched dimensions"
        )
    if src_kind == dst_kind:
        raise TypeError(
            f"Cannot {op_name} '{src_cls.__name__}' to '{target_cls.__name__}': "
            "source and target have the same underlying numeric type"
        )
    return src_kind, target_cls, dst_kind


class _StaticCastMixin:
    """Explicit numeric value conversion via ``x.static_cast(target_dtype)``."""

    def static_cast(self, target_dtype):
        _, target_cls, _ = _resolve_cast_target(
            'static_cast', self.__class__, target_dtype
        )
        return self._sh._instantiate_dtype(
            target_cls,
            f'{target_cls._get_target_type_name()}({self})'
        )


class Float(_StaticCastMixin, _ScalarComparisons, ArithmeticType, Scalar):
    _target_name = 'float'


class Int(
    _StaticCastMixin, _ScalarComparisons, _BitwiseMixin, ArithmeticType, Scalar
):
    _target_name = 'int'

    @staticmethod
    def _get_value_ref_static(concrete_cls, value):
        if (
            isinstance(value, numbers.Number)
            and not isinstance(value, numbers.Integral)
        ):
            return None
        return Scalar._get_value_ref_static(concrete_cls, value)

class Bool(Scalar):
    _target_name = 'bool'

    @staticmethod
    def _get_value_ref_static(concrete_cls, value):
        if isinstance(value, bool):
            return 'true' if value else 'false'
        if isinstance(value, numbers.Number):
            return None
        return super()._get_value_ref_static(concrete_cls, value)

