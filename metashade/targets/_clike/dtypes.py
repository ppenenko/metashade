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
import operator
from enum import Enum, auto

class ExprType(Enum):
    """Expression type for determining when parentheses are needed."""
    NONE = auto()       # Simple term (variable, literal) - no wrapping
    ARITHMETIC = auto() # Compound expression (a + b) - wrap in binary ops
    NEGATION = auto()   # Negation result (-a) - wrap only when negating again

class BaseType(base.BaseType):
    @classmethod
    def _get_value_ref(cls, value):
        if isinstance(value, ConstValue):
            if not issubclass(value._dtype_factory._get_dtype(), cls):
                return None
            return cls._get_value_ref(value.value)
        return cls._get_value_ref_static(cls, value)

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

class Float(_ScalarComparisons, ArithmeticType, Scalar):
    _target_name = 'float'

class Int(_ScalarComparisons, ArithmeticType, Scalar):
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

    def __invert__(self):
        expr = str(self)
        if self._name is None:
            expr = f'({expr})'
        return self._sh._instantiate_dtype(Bool, f'!{expr}')


class ConstValue:
    """Compile-time scalar value bound to a Metashade ``ConstExpr`` parameter.

    Operations with Python literals or other ``ConstValue`` instances fold at
    generation time into a new ``ConstValue``. Operations with runtime
    Metashade values automatically lower to the underlying target literal so
    mixed compile-time/runtime expressions emit clean target shader code.
    """

    @staticmethod
    def validate_value(dtype_factory, value, param_name=None):
        """Validate and normalize a Python value for a ``ConstExpr`` dtype."""
        dtype_cls = dtype_factory._get_dtype()
        prefix = (
            f"ConstExpr parameter '{param_name}'"
            if param_name is not None
            else 'ConstExpr'
        )
        if issubclass(dtype_cls, Bool):
            if not isinstance(value, bool):
                raise TypeError(
                    f"{prefix} expects 'bool', got '{type(value).__name__}'"
                )
            return value
        if issubclass(dtype_cls, Int):
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(
                    f"{prefix} expects 'int', got '{type(value).__name__}'"
                )
            return value
        if issubclass(dtype_cls, Float):
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise TypeError(
                    f"{prefix} expects 'float' or 'int', "
                    f"got '{type(value).__name__}'"
                )
            return float(value)
        raise TypeError(
            f"{prefix} does not support dtype '{dtype_cls.__name__}'"
        )

    def __init__(self, sh, dtype_factory, value):
        self._sh = sh
        self._dtype_factory = dtype_factory
        self.value = self.validate_value(dtype_factory, value)

    def _is_bool(self) -> bool:
        return issubclass(self._dtype_factory._get_dtype(), Bool)

    def _is_int(self) -> bool:
        return issubclass(self._dtype_factory._get_dtype(), Int)

    def _is_float(self) -> bool:
        return issubclass(self._dtype_factory._get_dtype(), Float)

    def _to_runtime(self):
        return self._dtype_factory(self.value)

    def __str__(self) -> str:
        return str(self._dtype_factory._get_dtype()._get_value_ref(self.value))

    def __repr__(self) -> str:
        dtype_name = self._dtype_factory._get_dtype().__name__
        return f'ConstValue({dtype_name}, {self.value!r})'

    def __bool__(self):
        raise TypeError(
            "Cannot convert ConstValue directly to Python bool; "
            "use 'with sh.if_(cond):' or 'if sh.constexpr(cond):'"
        )

    __hash__ = object.__hash__

    def _validate_numeric_operand(self, other):
        if isinstance(other, ConstValue):
            if self._is_int() and other._is_int():
                return other.value
            if self._is_float() and other._is_float():
                return other.value
            return None
        if isinstance(other, bool):
            return None
        if self._is_int():
            if isinstance(other, numbers.Integral):
                return int(other)
            return None
        if self._is_float():
            if isinstance(other, numbers.Real):
                return float(other)
            return None
        return None

    def __invert__(self):
        if self._is_bool():
            return ConstValue(self._sh, self._sh.Bool, not self.value)
        dtype_name = self._dtype_factory._get_dtype().__name__
        raise TypeError(
            f"bad operand type for unary ~: 'ConstValue({dtype_name})'"
        )

    def __neg__(self):
        if self._is_bool():
            raise TypeError("bad operand type for unary -: 'ConstValue(Bool)'")
        return ConstValue(self._sh, self._dtype_factory, -self.value)

    def __pos__(self):
        if self._is_bool():
            raise TypeError("bad operand type for unary +: 'ConstValue(Bool)'")
        return ConstValue(self._sh, self._dtype_factory, +self.value)

    def _binop(self, rhs, op_fn, is_div=False):
        if self._is_bool():
            return NotImplemented
        if isinstance(rhs, base.BaseType):
            return op_fn(self._to_runtime(), rhs)
        rhs_val = self._validate_numeric_operand(rhs)
        if rhs_val is None:
            return NotImplemented
        if is_div:
            res = (
                int(self.value / rhs_val)
                if self._is_int()
                else float(self.value / rhs_val)
            )
        else:
            res = op_fn(self.value, rhs_val)
        return ConstValue(self._sh, self._dtype_factory, res)

    def _rbinop(self, lhs, op_fn, is_div=False):
        if self._is_bool():
            return NotImplemented
        if isinstance(lhs, base.BaseType):
            return op_fn(lhs, self._to_runtime())
        lhs_val = self._validate_numeric_operand(lhs)
        if lhs_val is None:
            return NotImplemented
        if is_div:
            res = (
                int(lhs_val / self.value)
                if self._is_int()
                else float(lhs_val / self.value)
            )
        else:
            res = op_fn(lhs_val, self.value)
        return ConstValue(self._sh, self._dtype_factory, res)

    def __add__(self, rhs):
        return self._binop(rhs, operator.add)

    def __radd__(self, lhs):
        return self._rbinop(lhs, operator.add)

    def __sub__(self, rhs):
        return self._binop(rhs, operator.sub)

    def __rsub__(self, lhs):
        return self._rbinop(lhs, operator.sub)

    def __mul__(self, rhs):
        return self._binop(rhs, operator.mul)

    def __rmul__(self, lhs):
        return self._rbinop(lhs, operator.mul)

    def __truediv__(self, rhs):
        return self._binop(rhs, operator.truediv, is_div=True)

    def __rtruediv__(self, lhs):
        return self._rbinop(lhs, operator.truediv, is_div=True)

    def _compare(self, rhs, op_str, op_fn):
        if self._is_bool():
            if op_str not in ('==', '!='):
                raise TypeError(
                    f"'{op_str}' not supported for 'ConstValue(Bool)'"
                )
            if isinstance(rhs, bool):
                return ConstValue(
                    self._sh, self._sh.Bool, op_fn(self.value, rhs)
                )
            if isinstance(rhs, ConstValue) and rhs._is_bool():
                return ConstValue(
                    self._sh, self._sh.Bool, op_fn(self.value, rhs.value)
                )
            if isinstance(rhs, Bool):
                return self._sh._instantiate_dtype(
                    Bool, f'{self} {op_str} {rhs}'
                )
            raise TypeError(
                f"'{op_str}' not supported between 'ConstValue(Bool)' "
                f"and '{type(rhs).__name__}'"
            )

        if isinstance(rhs, base.BaseType):
            return op_fn(self._to_runtime(), rhs)
        rhs_val = self._validate_numeric_operand(rhs)
        if rhs_val is None:
            dtype_name = self._dtype_factory._get_dtype().__name__
            raise TypeError(
                f"'{op_str}' not supported between "
                f"'ConstValue({dtype_name})' and '{type(rhs).__name__}'"
            )
        return ConstValue(
            self._sh, self._sh.Bool, op_fn(self.value, rhs_val)
        )

    def __eq__(self, rhs):
        return self._compare(rhs, '==', operator.eq)

    def __ne__(self, rhs):
        return self._compare(rhs, '!=', operator.ne)

    def __lt__(self, rhs):
        return self._compare(rhs, '<', operator.lt)

    def __le__(self, rhs):
        return self._compare(rhs, '<=', operator.le)

    def __gt__(self, rhs):
        return self._compare(rhs, '>', operator.gt)

    def __ge__(self, rhs):
        return self._compare(rhs, '>=', operator.ge)


