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

"""Shared type-checking helpers for float intrinsics across shader targets."""

import metashade.targets._base.dtypes as base
import metashade.targets._clike.dtypes as clike
import metashade.targets._rtsl.dtypes as rtsl


def is_float_type(cls) -> bool:
    """Return True if ``cls`` is a scalar, vector, or matrix float dtype."""
    return (
        issubclass(cls, clike.Float)
        or (
            issubclass(cls, rtsl._RawVector)
            and issubclass(cls._element_type, clike.Float)
        )
        or issubclass(cls, rtsl._RawMatrixF)
    )


def resolve_lerp_args(weight, a, b):
    """Validate and resolve operands for ``weight.lerp(a, b)``.

    Returns ``(result_cls, a_ref, b_ref)``.

    - ``a`` and ``b`` must resolve to the same floating-point dtype.
      Exact class equality is required when both are Metashade dtypes so
      distinct semantic types (e.g. ``RgbF`` vs ``Float3``) are rejected.
      Python literals (numbers or matching-length sequences) are coerced
      to the other operand's dtype, or to ``weight.__class__`` when
      neither operand is a Metashade dtype.
    - ``weight`` must be either scalar ``Float`` or the exact same type
      as ``result_cls``.
    """
    a_is_dtype = isinstance(a, base.BaseType)
    b_is_dtype = isinstance(b, base.BaseType)

    if a_is_dtype and b_is_dtype:
        if a.__class__ is not b.__class__:
            raise TypeError(
                f"lerp operands must have matching types, got "
                f"'{type(a).__name__}' and '{type(b).__name__}'"
            )
        result_cls = a.__class__
        a_ref, b_ref = a, b
    elif a_is_dtype:
        result_cls = a.__class__
        a_ref = a
        b_ref = result_cls._get_value_ref(b)
        if b_ref is None:
            raise TypeError(
                f"Cannot convert lerp operand '{type(b).__name__}' "
                f"to '{result_cls.__name__}'"
            )
    elif b_is_dtype:
        result_cls = b.__class__
        b_ref = b
        a_ref = result_cls._get_value_ref(a)
        if a_ref is None:
            raise TypeError(
                f"Cannot convert lerp operand '{type(a).__name__}' "
                f"to '{result_cls.__name__}'"
            )
    else:
        result_cls = weight.__class__
        a_ref = result_cls._get_value_ref(a)
        if a_ref is None:
            raise TypeError(
                f"Cannot convert lerp operand '{type(a).__name__}' "
                f"to '{result_cls.__name__}'"
            )
        b_ref = result_cls._get_value_ref(b)
        if b_ref is None:
            raise TypeError(
                f"Cannot convert lerp operand '{type(b).__name__}' "
                f"to '{result_cls.__name__}'"
            )

    if not is_float_type(result_cls):
        raise TypeError(
            f"lerp requires floating-point operands, got "
            f"'{result_cls.__name__}'"
        )

    if (
        not isinstance(weight, clike.Float)
        and weight.__class__ is not result_cls
    ):
        raise TypeError(
            f"lerp weight must be 'Float' or '{result_cls.__name__}', "
            f"got '{type(weight).__name__}'"
        )

    return result_cls, a_ref, b_ref


def resolve_pow_exponent(base_val, exponent):
    """Validate and resolve the exponent for ``base_val.pow(exponent)``.

    Returns ``(exp_ref, is_scalar_broadcast)``, where
    ``is_scalar_broadcast`` is ``True`` when ``base_val`` is a non-scalar
    float type (vector/matrix) and ``exponent`` is a scalar ``Float`` or
    Python numeric literal.

    - ``base_val`` must be a floating-point dtype.
    - ``exponent`` may be:
      * the exact same dtype as ``base_val``,
      * scalar ``Float``,
      * a Python numeric literal (excluding ``bool``), or
      * a literal value convertible via ``base_val.__class__._get_value_ref``.
    """
    base_cls = base_val.__class__
    if not is_float_type(base_cls):
        raise TypeError(
            f"pow requires a floating-point base, got '{base_cls.__name__}'"
        )

    base_is_scalar = isinstance(base_val, clike.Float)

    if isinstance(exponent, base.BaseType):
        if exponent.__class__ is base_cls:
            return exponent, False
        if isinstance(exponent, clike.Float):
            return exponent, not base_is_scalar
        raise TypeError(
            f"Incompatible pow exponent '{type(exponent).__name__}' "
            f"for base '{base_cls.__name__}'"
        )

    # Scalar numeric literal (clike.Scalar rejects bool).
    scalar_ref = clike.Float._get_value_ref(exponent)
    if scalar_ref is not None:
        return scalar_ref, not base_is_scalar

    # Non-scalar literal (e.g. matching-length numeric sequence for vectors).
    vec_ref = base_cls._get_value_ref(exponent)
    if vec_ref is not None:
        return vec_ref, False

    raise TypeError(
        f"Incompatible pow exponent '{type(exponent).__name__}' "
        f"for base '{base_cls.__name__}'"
    )
