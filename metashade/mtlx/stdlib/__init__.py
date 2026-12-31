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
Single-source Metashade re-implementations of MaterialX ``stdlib`` source-code
nodes for both ``genglsl`` and ``genosl`` targets.
"""

from __future__ import annotations

from collections.abc import Callable

from metashade.mtlx import dtypes as mtlx_dtypes

# Matches MaterialX's ``M_FLOAT_EPS`` (1e-8) in genglsl and genosl.
FLOAT_EPS = 1e-8

_VECTOR_COMPONENTS = {
    'vector2': ('x', 'y'),
    'vector3': ('x', 'y', 'z'),
    'vector4': ('x', 'y', 'z', 'w'),
}


def resolve_dtype(sh, mtlx_type: str):
    """Resolve a MaterialX type name to a Metashade dtype factory on *sh*."""
    dtype_factory = mtlx_dtypes.mtlx_to_metashade_dtype(mtlx_type, sh)
    if dtype_factory is None:
        raise ValueError(
            f"Unsupported MaterialX type '{mtlx_type}' for generator {type(sh)}"
        )
    return dtype_factory


def apply_per_channel(
    sh,
    mtlx_type: str,
    scalar_fn: Callable,
    *args,
):
    """Apply a scalar shader function component-wise across a MaterialX type.

    Uses portable member access so the emitted code is valid for both GLSL
    (``vec2``/``vec3``/``vec4``) and OSL (``vector2``/``vector``/``vector4``/
    ``color``/``color4``).
    """
    if mtlx_type == 'float':
        return scalar_fn(*args)

    if mtlx_type == 'color3':
        return sh.RgbF(tuple(
            scalar_fn(*(getattr(arg, ch) for arg in args))
            for ch in ('r', 'g', 'b')
        ))

    if mtlx_type == 'color4':
        rgb = sh.RgbF(tuple(
            scalar_fn(*(getattr(arg.rgb, ch) for arg in args))
            for ch in ('r', 'g', 'b')
        ))
        alpha = scalar_fn(*(arg.a for arg in args))
        return sh.RgbaF(rgb=rgb, a=alpha)

    components = _VECTOR_COMPONENTS.get(mtlx_type)
    if components is not None:
        dtype_factory = resolve_dtype(sh, mtlx_type)
        return dtype_factory(tuple(
            scalar_fn(*(getattr(arg, ch) for arg in args))
            for ch in components
        ))

    raise ValueError(f"Unsupported per-channel MaterialX type '{mtlx_type}'")


def apply_rgb_preserving_alpha(
    sh,
    mtlx_type: str,
    rgb_fn: Callable,
    color_val,
):
    """Apply an RGB transform to ``color3`` or ``color4`` (preserving alpha)."""
    if mtlx_type == 'color3':
        return rgb_fn(color_val)
    if mtlx_type == 'color4':
        return sh.RgbaF(rgb=rgb_fn(color_val.rgb), a=color_val.a)
    raise ValueError(
        f"Expected 'color3' or 'color4', got '{mtlx_type}'"
    )


from . import color, compositing  # noqa: E402

COLOR_NODEDEFS = color.NODEDEFS
COMPOSITING_NODEDEFS = compositing.NODEDEFS
ALL_NODEDEFS = COLOR_NODEDEFS + COMPOSITING_NODEDEFS


def generate(ctx) -> None:
    """Emit all stdlib Color Adjustment and Compositing overrides into *ctx*."""
    color.generate(ctx)
    compositing.generate(ctx)
