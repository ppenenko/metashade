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
GLSL intrinsic function mixins.

This module provides GLSL-specific implementations of intrinsic functions
that are used by metashade.std. Where HLSL and GLSL differ (e.g., saturate),
this module provides the appropriate GLSL equivalent.
"""


import metashade.targets._rtsl._intrinsics as rtsl_intrinsics


class FloatIntrinsicsMixin:
    """Mixin providing float intrinsic methods for GLSL types."""

    def clamp(self, min_val, max_val):
        """Clamp value to range [min_val, max_val]."""
        return self._sh._instantiate_dtype(
            self.__class__,
            f'clamp({self}, {min_val}, {max_val})'
        )

    def pow(self, y):
        """Raise to power y."""
        y_ref, is_scalar_broadcast = rtsl_intrinsics.resolve_pow_exponent(
            self, y
        )
        if is_scalar_broadcast:
            y_ref = f'{self._get_target_type_name()}({y_ref})'
        return self._sh._instantiate_dtype(
            self.__class__,
            f'pow({self}, {y_ref})'
        )

    def lerp(self, a, b):
        """Linear interpolation: mix(a, b, self)."""
        result_cls, a_ref, b_ref = rtsl_intrinsics.resolve_lerp_args(
            self, a, b
        )
        return self._sh._instantiate_dtype(
            result_cls,
            f'mix({a_ref}, {b_ref}, {self})'
        )

    def saturate(self):
        """Clamp value to range [0, 1]. GLSL polyfill using clamp."""
        return self.clamp(0.0, 1.0)

    def sqrt(self):
        """Square root."""
        return self._sh._instantiate_dtype(
            self.__class__,
            f'sqrt({self})'
        )

    def floor(self):
        """Round down to the nearest integer."""
        return self._sh._instantiate_dtype(
            self.__class__,
            f'floor({self})'
        )

    def sin(self):
        return self._sh._instantiate_dtype(
            self.__class__, f'sin({self})'
        )

    def cos(self):
        return self._sh._instantiate_dtype(
            self.__class__, f'cos({self})'
        )

    def radians(self):
        return self._sh._instantiate_dtype(
            self.__class__, f'radians({self})'
        )
