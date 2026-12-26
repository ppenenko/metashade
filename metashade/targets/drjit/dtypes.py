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
Live Dr.Jit-backed Metashade data types.

Unlike the C-like text codegen targets in ``metashade.targets._clike``, these
types wrap live Dr.Jit values (``dr.scalar``, ``dr.llvm``, ``dr.llvm.ad``,
``dr.cuda``, or active-variant ``mitsuba`` arrays) and delegate operators and
intrinsics directly to Dr.Jit tracing.
"""

import collections.abc
import numbers
import sys

import drjit as dr
import metashade.targets._base.dtypes as base


def _mask_not(mask):
    return (not mask) if isinstance(mask, bool) else ~mask


def _mask_and(lhs, rhs):
    if isinstance(lhs, bool) and isinstance(rhs, bool):
        return lhs and rhs
    return lhs & rhs


def _mask_or(lhs, rhs):
    if isinstance(lhs, bool) and isinstance(rhs, bool):
        return lhs or rhs
    return lhs | rhs


def unwrap(value):
    """Return the underlying Dr.Jit / Python value of a Metashade wrapper."""
    return value._value if isinstance(value, DrJitValue) else value


class DrJitValue(base.BaseType):
    """Base class for all live Dr.Jit-backed Metashade data types."""

    _backend_attr: str = None

    def __init__(self, value=None, *, _sh=None, _raw=False):
        self._sh = _sh
        self._name = None
        self._is_lvalue = False
        self._expression = None

        if _raw:
            self._value = value
        else:
            if _sh is None:
                raise RuntimeError(
                    f"'{type(self).__name__}' must be instantiated through a "
                    "drjit.Generator (e.g. sh.Float(1.0))"
                )
            self._value = self.__class__._coerce(value, _sh._backend)

    @property
    def value(self):
        """The underlying live Dr.Jit array or scalar."""
        return self._value

    def unwrap(self):
        """Return the underlying live Dr.Jit array or scalar."""
        return self._value

    def _clone(self):
        """Create a shallow rvalue copy so new locals do not alias old ones."""
        return self.__class__(self._value, _sh=self._sh, _raw=True)

    @classmethod
    def _backend_type(cls, backend):
        return getattr(backend, cls._backend_attr)

    @classmethod
    def _coerce(cls, value, backend):
        raise NotImplementedError

    def _assign(self, value):
        if value is self:
            return
        coerced = self.__class__._coerce(value, self._sh._backend)
        mask = self._sh._active_mask()
        if mask is None:
            self._value = coerced
        else:
            self._value = dr.select(mask, coerced, self._value)

    def _bind(self, sh, name, allow_init=True):
        self._name = name
        self._is_lvalue = True
        self._set_generator(sh)

    def __repr__(self):
        return f'{type(self).__name__}({self._value!r})'

    def __str__(self):
        return str(self._value)


class _FloatIntrinsicsMixin:
    """Float and float-vector intrinsic methods matching Metashade GLSL/OSL."""

    def _wrap_same(self, raw_value):
        return self.__class__(raw_value, _sh=self._sh, _raw=True)

    def clamp(self, min_val, max_val):
        lo = self.__class__._coerce_broadcast(min_val, self._sh._backend)
        hi = self.__class__._coerce_broadcast(max_val, self._sh._backend)
        return self._wrap_same(dr.clip(self._value, lo, hi))

    def saturate(self):
        return self.clamp(0.0, 1.0)

    def pow(self, y):
        exp_val = self.__class__._coerce_broadcast(y, self._sh._backend)
        return self._wrap_same(dr.power(self._value, exp_val))

    def lerp(self, a, b):
        """Linear interpolation: mix(a, b, self) -> (1 - self) * a + self * b."""
        target_cls = a.__class__ if isinstance(a, DrJitValue) else self.__class__
        a_val = target_cls._coerce(a, self._sh._backend)
        b_val = target_cls._coerce(b, self._sh._backend)
        return target_cls(
            dr.lerp(a_val, b_val, self._value), _sh=self._sh, _raw=True
        )

    def sqrt(self):
        return self._wrap_same(dr.sqrt(self._value))

    def abs(self):
        return self._wrap_same(dr.abs(self._value))

    def floor(self):
        return self._wrap_same(dr.floor(self._value))

    def ceil(self):
        return self._wrap_same(dr.ceil(self._value))

    def round(self):
        return self._wrap_same(dr.round(self._value))

    def fract(self):
        return self._wrap_same(self._value - dr.floor(self._value))

    def sin(self):
        return self._wrap_same(dr.sin(self._value))

    def cos(self):
        return self._wrap_same(dr.cos(self._value))

    def tan(self):
        return self._wrap_same(dr.tan(self._value))

    def asin(self):
        return self._wrap_same(dr.asin(self._value))

    def acos(self):
        return self._wrap_same(dr.acos(self._value))

    def exp(self):
        return self._wrap_same(dr.exp(self._value))

    def log(self):
        return self._wrap_same(dr.log(self._value))

    def min(self, other):
        other_val = self.__class__._coerce_broadcast(other, self._sh._backend)
        return self._wrap_same(dr.minimum(self._value, other_val))

    def max(self, other):
        other_val = self.__class__._coerce_broadcast(other, self._sh._backend)
        return self._wrap_same(dr.maximum(self._value, other_val))

    def radians(self):
        return self._wrap_same(dr.deg2rad(self._value))


class _Scalar(DrJitValue):
    """Base class for Dr.Jit scalar types (Float, Int, Bool)."""

    @classmethod
    def _coerce_broadcast(cls, value, backend):
        return cls._coerce(value, backend)


class _ArithmeticScalar(_Scalar):
    """Arithmetic and comparison operators for scalar Float and Int."""

    def _binary_op(self, rhs, fn, reverse=False):
        if isinstance(rhs, bool):
            return NotImplemented
        try:
            rhs_val = self.__class__._coerce(rhs, self._sh._backend)
        except TypeError:
            return NotImplemented
        res = fn(rhs_val, self._value) if reverse else fn(self._value, rhs_val)
        return self.__class__(res, _sh=self._sh, _raw=True)

    def _inplace_op(self, rhs, fn):
        if not self._is_lvalue:
            raise RuntimeError("Can't modify an rvalue")
        rhs_val = self.__class__._coerce(rhs, self._sh._backend)
        self._assign(
            self.__class__(fn(self._value, rhs_val), _sh=self._sh, _raw=True)
        )
        return self

    def __add__(self, rhs):
        return self._binary_op(rhs, lambda a, b: a + b)

    def __radd__(self, lhs):
        return self._binary_op(lhs, lambda a, b: a + b, reverse=True)

    def __iadd__(self, rhs):
        return self._inplace_op(rhs, lambda a, b: a + b)

    def __sub__(self, rhs):
        return self._binary_op(rhs, lambda a, b: a - b)

    def __rsub__(self, lhs):
        return self._binary_op(lhs, lambda a, b: a - b, reverse=True)

    def __isub__(self, rhs):
        return self._inplace_op(rhs, lambda a, b: a - b)

    def __mul__(self, rhs):
        return self._binary_op(rhs, lambda a, b: a * b)

    def __rmul__(self, lhs):
        return self._binary_op(lhs, lambda a, b: a * b, reverse=True)

    def __imul__(self, rhs):
        return self._inplace_op(rhs, lambda a, b: a * b)

    def __truediv__(self, rhs):
        return self._binary_op(rhs, self._div_fn)

    def __rtruediv__(self, lhs):
        return self._binary_op(lhs, self._div_fn, reverse=True)

    def __itruediv__(self, rhs):
        return self._inplace_op(rhs, self._div_fn)

    def __neg__(self):
        return self.__class__(-self._value, _sh=self._sh, _raw=True)

    def _compare(self, rhs, op_name, fn):
        if isinstance(rhs, bool):
            raise TypeError(
                f"'{op_name}' not supported between "
                f"'{type(self).__name__}' and 'bool'"
            )
        try:
            rhs_val = self.__class__._coerce(rhs, self._sh._backend)
        except TypeError as exc:
            raise TypeError(
                f"'{op_name}' not supported between "
                f"'{type(self).__name__}' and '{type(rhs).__name__}'"
            ) from exc
        raw_bool = self._sh._backend.Bool(fn(self._value, rhs_val))
        return Bool(raw_bool, _sh=self._sh, _raw=True)

    def __lt__(self, rhs):
        return self._compare(rhs, '<', lambda a, b: a < b)

    def __le__(self, rhs):
        return self._compare(rhs, '<=', lambda a, b: a <= b)

    def __gt__(self, rhs):
        return self._compare(rhs, '>', lambda a, b: a > b)

    def __ge__(self, rhs):
        return self._compare(rhs, '>=', lambda a, b: a >= b)

    def __eq__(self, rhs):
        return self._compare(rhs, '==', lambda a, b: a == b)

    def __ne__(self, rhs):
        return self._compare(rhs, '!=', lambda a, b: a != b)

    __hash__ = object.__hash__


class Float(_FloatIntrinsicsMixin, _ArithmeticScalar):
    """32-bit floating-point scalar (or vectorized lane array) in Dr.Jit."""

    _backend_attr = 'Float'

    @staticmethod
    def _div_fn(a, b):
        return a / b

    @classmethod
    def _coerce(cls, value, backend):
        target = cls._backend_type(backend)
        if value is None:
            return target(0.0)
        if isinstance(value, Float):
            return value._value
        if isinstance(value, (DrJitValue, bool)):
            raise TypeError(
                f"Cannot initialize 'Float' from '{type(value).__name__}'"
            )
        if isinstance(value, target):
            return value
        if isinstance(value, numbers.Real):
            return target(float(value))
        # Allow passing e.g. Python lists or numpy arrays when explicitly
        # calling sh.Float([1.0, 2.0]) or passing raw Dr.Jit Float arrays.
        if dr.is_float_v(value) or (
            isinstance(value, collections.abc.Sequence)
            and not isinstance(value, (str, bytes))
        ):
            return target(value)
        raise TypeError(
            f"Cannot initialize 'Float' from '{type(value).__name__}'"
        )


class Int(_ArithmeticScalar):
    """32-bit signed integer scalar (or vectorized lane array) in Dr.Jit."""

    _backend_attr = 'Int'

    @staticmethod
    def _div_fn(a, b):
        return a // b

    @classmethod
    def _coerce(cls, value, backend):
        target = cls._backend_type(backend)
        if value is None:
            return target(0)
        if isinstance(value, Int):
            return value._value
        if isinstance(value, (DrJitValue, bool)):
            raise TypeError(
                f"Cannot initialize 'Int' from '{type(value).__name__}'"
            )
        if isinstance(value, target):
            return value
        if isinstance(value, numbers.Integral):
            return target(int(value))
        if dr.is_integral_v(value) or (
            isinstance(value, collections.abc.Sequence)
            and not isinstance(value, (str, bytes))
        ):
            return target(value)
        raise TypeError(
            f"Cannot initialize 'Int' from '{type(value).__name__}'"
        )


class Bool(_Scalar):
    """Boolean scalar (or vectorized lane mask) in Dr.Jit."""

    _backend_attr = 'Bool'

    @classmethod
    def _coerce(cls, value, backend):
        target = cls._backend_type(backend)
        if value is None:
            return target(False)
        if isinstance(value, Bool):
            return value._value
        if isinstance(value, bool):
            return target(value)
        if isinstance(value, target) or dr.is_mask_v(value):
            return target(value)
        if (
            isinstance(value, collections.abc.Sequence)
            and not isinstance(value, (str, bytes))
            and all(isinstance(el, bool) for el in value)
        ):
            return target(value)
        raise TypeError(
            f"Cannot initialize 'Bool' from '{type(value).__name__}'"
        )

    def __invert__(self):
        return Bool(_mask_not(self._value), _sh=self._sh, _raw=True)

    def __and__(self, rhs):
        rhs_val = Bool._coerce(rhs, self._sh._backend)
        return Bool(_mask_and(self._value, rhs_val), _sh=self._sh, _raw=True)

    def __or__(self, rhs):
        rhs_val = Bool._coerce(rhs, self._sh._backend)
        return Bool(_mask_or(self._value, rhs_val), _sh=self._sh, _raw=True)


class _Vector(DrJitValue):
    """Base class for 2/3/4-component Dr.Jit vectors."""

    _dim: int = 0
    _element_type = None
    _swizzle_str: str = 'xyzw'

    @classmethod
    def _get_related_type(cls, dim: int):
        if dim == 1:
            return cls._element_type
        if dim not in (2, 3, 4):
            raise RuntimeError(f'Unsupported vector width: {dim}')
        type_name = f'{cls._element_type.__name__}{dim}'
        return getattr(sys.modules[cls.__module__], type_name)

    @classmethod
    def _coerce_broadcast(cls, value, backend):
        try:
            return cls._element_type._coerce(value, backend)
        except TypeError:
            return cls._coerce(value, backend)

    @classmethod
    def _coerce(cls, value, backend):
        target = cls._backend_type(backend)
        if value is None:
            return target(cls._element_type._coerce(None, backend))
        if isinstance(value, _Vector):
            if value._dim == cls._dim and value._element_type is cls._element_type:
                return target(value._value)
            raise TypeError(
                f"Cannot initialize '{cls.__name__}' from "
                f"'{type(value).__name__}'"
            )
        if isinstance(value, cls._element_type):
            return target(value._value)
        if isinstance(value, target):
            return value
        # Accept compatible Dr.Jit / Mitsuba arrays (e.g. mi.Point2f, mi.Color3f)
        if dr.is_array_v(value) and dr.size_v(value) == cls._dim:
            return target(value)
        if isinstance(value, bool):
            raise TypeError(f"Cannot initialize '{cls.__name__}' from 'bool'")
        if isinstance(value, numbers.Real):
            return target(cls._element_type._coerce(value, backend))
        if (
            isinstance(value, collections.abc.Sequence)
            and not isinstance(value, (str, bytes))
            and len(value) == cls._dim
        ):
            comps = [
                cls._element_type._coerce(el, backend) for el in value
            ]
            return target(*comps)
        raise TypeError(
            f"Cannot initialize '{cls.__name__}' from '{type(value).__name__}'"
        )

    def _component(self, index: int):
        return self._value[index]

    def __getattr__(self, name):
        """Implements GLSL/HLSL-style swizzling (e.g. .x, .xy, .rgb)."""
        swizzle = self.__class__._swizzle_str
        if (
            not name
            or len(name) > 4
            or any(
                (ch not in swizzle) or (swizzle.index(ch) >= self._dim)
                for ch in name
            )
        ):
            raise AttributeError(
                f"'{type(self).__name__}' object has no attribute '{name}'"
            )

        indices = [swizzle.index(ch) for ch in name]
        result_cls = self._get_related_type(len(indices))
        if len(indices) == 1:
            return result_cls(
                self._component(indices[0]), _sh=self._sh, _raw=True
            )
        target = result_cls._backend_type(self._sh._backend)
        comps = [self._component(i) for i in indices]
        return result_cls(target(*comps), _sh=self._sh, _raw=True)

    def _try_swizzle_assign(self, name, value) -> bool:
        swizzle = self.__class__._swizzle_str
        if not name or len(name) > 4:
            return False
        indices = []
        seen = set()
        for ch in name:
            if ch not in swizzle:
                return False
            idx = swizzle.index(ch)
            if idx >= self._dim or idx in seen:
                return False
            seen.add(idx)
            indices.append(idx)

        target_cls = self._get_related_type(len(indices))
        coerced = target_cls._coerce(value, self._sh._backend)
        comps = [self._component(i) for i in range(self._dim)]
        if len(indices) == 1:
            comps[indices[0]] = coerced
        else:
            for slot, idx in enumerate(indices):
                comps[idx] = coerced[slot]

        new_vec = self.__class__._backend_type(self._sh._backend)(*comps)
        self._assign(self.__class__(new_vec, _sh=self._sh, _raw=True))
        return True

    def __setattr__(self, name, value):
        if not name.startswith('_') and self._try_swizzle_assign(name, value):
            return
        object.__setattr__(self, name, value)

    def _vector_binary_op(self, rhs, fn, allow_scalar=False, reverse=False):
        if isinstance(rhs, bool):
            return NotImplemented
        if isinstance(rhs, _Vector):
            if (
                rhs._dim != self._dim
                or rhs._element_type is not self._element_type
            ):
                return NotImplemented
            rhs_val = rhs._value
        elif allow_scalar:
            try:
                rhs_val = self._element_type._coerce(rhs, self._sh._backend)
            except TypeError:
                return NotImplemented
        else:
            try:
                rhs_val = self.__class__._coerce(rhs, self._sh._backend)
            except TypeError:
                return NotImplemented

        res = fn(rhs_val, self._value) if reverse else fn(self._value, rhs_val)
        return self.__class__(res, _sh=self._sh, _raw=True)

    def _vector_inplace_op(self, rhs, fn, allow_scalar=False):
        if not self._is_lvalue:
            raise RuntimeError("Can't modify an rvalue")
        res = self._vector_binary_op(rhs, fn, allow_scalar=allow_scalar)
        if res is NotImplemented:
            raise ArithmeticError('Type mismatch')
        self._assign(res)
        return self

    def __add__(self, rhs):
        return self._vector_binary_op(rhs, lambda a, b: a + b)

    def __radd__(self, lhs):
        return self._vector_binary_op(lhs, lambda a, b: a + b, reverse=True)

    def __iadd__(self, rhs):
        return self._vector_inplace_op(rhs, lambda a, b: a + b)

    def __sub__(self, rhs):
        return self._vector_binary_op(rhs, lambda a, b: a - b)

    def __rsub__(self, lhs):
        return self._vector_binary_op(lhs, lambda a, b: a - b, reverse=True)

    def __isub__(self, rhs):
        return self._vector_inplace_op(rhs, lambda a, b: a - b)

    def __mul__(self, rhs):
        return self._vector_binary_op(
            rhs, lambda a, b: a * b, allow_scalar=True
        )

    def __rmul__(self, lhs):
        return self._vector_binary_op(
            lhs, lambda a, b: a * b, allow_scalar=True, reverse=True
        )

    def __imul__(self, rhs):
        return self._vector_inplace_op(
            rhs, lambda a, b: a * b, allow_scalar=True
        )

    def __truediv__(self, rhs):
        return self._vector_binary_op(
            rhs, self._element_type._div_fn, allow_scalar=True
        )

    def __itruediv__(self, rhs):
        return self._vector_inplace_op(
            rhs, self._element_type._div_fn, allow_scalar=True
        )

    def __neg__(self):
        return self.__class__(-self._value, _sh=self._sh, _raw=True)

    def dot(self, rhs):
        rhs_val = self.__class__._coerce(rhs, self._sh._backend)
        return self._element_type(
            dr.dot(self._value, rhs_val), _sh=self._sh, _raw=True
        )

    def __matmul__(self, rhs):
        return self.dot(rhs)


class _FloatVector(_FloatIntrinsicsMixin, _Vector):
    _element_type = Float

    def normalize(self):
        return self._wrap_same(dr.normalize(self._value))

    def length(self):
        return Float(dr.norm(self._value), _sh=self._sh, _raw=True)

    def reflect(self, normal):
        n_val = self.__class__._coerce(normal, self._sh._backend)
        reflected = self._value - 2.0 * dr.dot(self._value, n_val) * n_val
        return self._wrap_same(reflected)


class _IntVector(_Vector):
    _element_type = Int


class Float2(_FloatVector):
    _dim = 2
    _backend_attr = 'Array2f'


class Float3(_FloatVector):
    _dim = 3
    _backend_attr = 'Array3f'

    def cross(self, rhs):
        rhs_val = self.__class__._coerce(rhs, self._sh._backend)
        return self._wrap_same(dr.cross(self._value, rhs_val))


class Float4(_FloatVector):
    _dim = 4
    _backend_attr = 'Array4f'

    def __init__(self, value=None, *, xyz=None, w=None, _sh=None, _raw=False):
        if xyz is not None:
            if value is not None:
                raise RuntimeError('Conflicting arguments')
            if _sh is None:
                raise RuntimeError(
                    "Float4 must be instantiated through a drjit.Generator"
                )
            xyz_val = Float3._coerce(xyz, _sh._backend)
            w_val = Float._coerce(w, _sh._backend)
            raw = _sh._backend.Array4f(
                xyz_val[0], xyz_val[1], xyz_val[2], w_val
            )
            super().__init__(raw, _sh=_sh, _raw=True)
        else:
            if w is not None:
                raise RuntimeError('Conflicting arguments')
            super().__init__(value, _sh=_sh, _raw=_raw)


class Int2(_IntVector):
    _dim = 2
    _backend_attr = 'Array2i'


class Int3(_IntVector):
    _dim = 3
    _backend_attr = 'Array3i'


class Int4(_IntVector):
    _dim = 4
    _backend_attr = 'Array4i'


class Vector2f(Float2):
    pass


class Vector3f(Float3):
    pass


class Vector4f(Float4):
    pass


class Point2f(Float2):
    pass


class Point3f(Float3):
    pass


class RgbF(Float3):
    _swizzle_str = 'rgb'


class RgbaF(Float4):
    _swizzle_str = 'rgba'

    def __init__(self, value=None, *, rgb=None, a=None, _sh=None, _raw=False):
        if rgb is not None:
            if isinstance(rgb, Float3) and not isinstance(rgb, RgbF):
                raise RuntimeError('"rgb" must be convertible to RgbF')
            super().__init__(value, xyz=rgb, w=a, _sh=_sh, _raw=_raw)
        else:
            super().__init__(value, w=a, _sh=_sh, _raw=_raw)
