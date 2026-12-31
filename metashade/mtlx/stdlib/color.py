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
MaterialX ``stdlib`` Color Adjustment source-code node overrides in Metashade.

Generates single-source ``genglsl`` and ``genosl`` implementations targeting
stock MaterialX ``ND_*`` nodedefs:
- ``luminance`` (``color3``, ``color4``)
- ``rgbtohsv`` (``color3``, ``color4``)
- ``hsvtorgb`` (``color3``, ``color4``)
- ``smoothstep`` (``float``, ``color3``, ``color4``, ``vector2``, ``vector3``,
  ``vector4``)
"""

from __future__ import annotations

from metashade.mtlx.stdlib import (
    apply_per_channel,
    apply_rgb_preserving_alpha,
    resolve_dtype,
)

LUMINANCE_TYPES = ('color3', 'color4')
RGBTOHSV_TYPES = ('color3', 'color4')
HSVTORGB_TYPES = ('color3', 'color4')
SMOOTHSTEP_TYPES = (
    'float', 'color3', 'color4', 'vector2', 'vector3', 'vector4',
)

NODEDEFS = (
    tuple(f'ND_luminance_{t}' for t in LUMINANCE_TYPES)
    + tuple(f'ND_rgbtohsv_{t}' for t in RGBTOHSV_TYPES)
    + tuple(f'ND_hsvtorgb_{t}' for t in HSVTORGB_TYPES)
    + tuple(f'ND_smoothstep_{t}' for t in SMOOTHSTEP_TYPES)
)


def generate_luminance(ctx) -> None:
    """Emit ``ND_luminance_{color3,color4}`` overrides into *ctx*."""
    sh = ctx._sh
    for mtlx_type in LUMINANCE_TYPES:
        dtype = resolve_dtype(sh, mtlx_type)
        func_name = f'mx_metashade_luminance_{mtlx_type}'
        with sh.function(func_name)(
            in_=dtype,
            lumacoeffs=sh.RgbF,
            out_=sh.Out(dtype),
        ):
            sh.out_ = apply_rgb_preserving_alpha(
                sh,
                mtlx_type,
                lambda rgb: sh.RgbF(rgb.dot(sh.lumacoeffs)),
                sh.in_,
            )

        ctx.add_node_impl(
            func_name=func_name,
            mx_doc_string=(
                f'Metashade override for MaterialX luminance ({mtlx_type})'
            ),
            nodedef_name=f'ND_luminance_{mtlx_type}',
        )


def _define_rgbtohsv_helper(sh):
    """Define shared Foley & van Dam RGB-to-HSV helper matching MaterialX."""
    helper_name = 'mx_metashade_rgbtohsv'
    if hasattr(sh, helper_name):
        return getattr(sh, helper_name)

    with sh.function(helper_name, sh.RgbF)(c=sh.RgbF):
        sh.r = sh.c.r
        sh.g = sh.c.g
        sh.b = sh.c.b
        sh.mincomp = sh.r.min(sh.g.min(sh.b))
        sh.maxcomp = sh.r.max(sh.g.max(sh.b))
        sh.delta = sh.maxcomp - sh.mincomp
        sh.h = sh.Float(0.0)
        sh.s = sh.Float(0.0)
        sh.v = sh.maxcomp
        with sh.if_(sh.maxcomp > 0.0):
            sh.s = sh.delta / sh.maxcomp
        with sh.if_(sh.s > 0.0):
            with sh.if_(sh.r >= sh.maxcomp):
                sh.h = (sh.g - sh.b) / sh.delta
            with sh.else_():
                with sh.if_(sh.g >= sh.maxcomp):
                    sh.h = sh.Float(2.0) + (sh.b - sh.r) / sh.delta
                with sh.else_():
                    sh.h = sh.Float(4.0) + (sh.r - sh.g) / sh.delta
            sh.h *= 1.0 / 6.0
            with sh.if_(sh.h < 0.0):
                sh.h += 1.0
        sh.return_(sh.RgbF((sh.h, sh.s, sh.v)))

    return getattr(sh, helper_name)


def generate_rgbtohsv(ctx) -> None:
    """Emit ``ND_rgbtohsv_{color3,color4}`` overrides into *ctx*."""
    sh = ctx._sh
    helper = _define_rgbtohsv_helper(sh)
    for mtlx_type in RGBTOHSV_TYPES:
        dtype = resolve_dtype(sh, mtlx_type)
        func_name = f'mx_metashade_rgbtohsv_{mtlx_type}'
        with sh.function(func_name)(
            in_=dtype,
            out_=sh.Out(dtype),
        ):
            sh.out_ = apply_rgb_preserving_alpha(
                sh,
                mtlx_type,
                lambda rgb: helper(c=rgb),
                sh.in_,
            )

        ctx.add_node_impl(
            func_name=func_name,
            mx_doc_string=(
                f'Metashade override for MaterialX rgbtohsv ({mtlx_type})'
            ),
            nodedef_name=f'ND_rgbtohsv_{mtlx_type}',
        )


def _define_hsvtorgb_helper(sh):
    """Define shared Foley & van Dam HSV-to-RGB helper matching MaterialX."""
    helper_name = 'mx_metashade_hsvtorgb'
    if hasattr(sh, helper_name):
        return getattr(sh, helper_name)

    with sh.function(helper_name, sh.RgbF)(hsv=sh.RgbF):
        sh.h = sh.hsv.r
        sh.s = sh.hsv.g
        sh.v = sh.hsv.b
        with sh.if_(sh.s < 0.0001):
            sh.return_(sh.RgbF((sh.v, sh.v, sh.v)))
        sh.h = (sh.h - sh.h.floor()) * 6.0
        sh.hi = sh.h.floor()
        sh.f = sh.h - sh.hi
        sh.p = sh.v * (sh.Float(1.0) - sh.s)
        sh.q = sh.v * (sh.Float(1.0) - sh.s * sh.f)
        sh.t = sh.v * (sh.Float(1.0) - sh.s * (sh.Float(1.0) - sh.f))
        with sh.if_(sh.hi < 1.0):
            sh.return_(sh.RgbF((sh.v, sh.t, sh.p)))
        with sh.if_(sh.hi < 2.0):
            sh.return_(sh.RgbF((sh.q, sh.v, sh.p)))
        with sh.if_(sh.hi < 3.0):
            sh.return_(sh.RgbF((sh.p, sh.v, sh.t)))
        with sh.if_(sh.hi < 4.0):
            sh.return_(sh.RgbF((sh.p, sh.q, sh.v)))
        with sh.if_(sh.hi < 5.0):
            sh.return_(sh.RgbF((sh.t, sh.p, sh.v)))
        sh.return_(sh.RgbF((sh.v, sh.p, sh.q)))

    return getattr(sh, helper_name)


def generate_hsvtorgb(ctx) -> None:
    """Emit ``ND_hsvtorgb_{color3,color4}`` overrides into *ctx*."""
    sh = ctx._sh
    helper = _define_hsvtorgb_helper(sh)
    for mtlx_type in HSVTORGB_TYPES:
        dtype = resolve_dtype(sh, mtlx_type)
        func_name = f'mx_metashade_hsvtorgb_{mtlx_type}'
        with sh.function(func_name)(
            in_=dtype,
            out_=sh.Out(dtype),
        ):
            sh.out_ = apply_rgb_preserving_alpha(
                sh,
                mtlx_type,
                lambda hsv: helper(hsv=hsv),
                sh.in_,
            )

        ctx.add_node_impl(
            func_name=func_name,
            mx_doc_string=(
                f'Metashade override for MaterialX hsvtorgb ({mtlx_type})'
            ),
            nodedef_name=f'ND_hsvtorgb_{mtlx_type}',
        )


def _define_smoothstep_helper(sh):
    """Define guarded scalar smoothstep helper matching MaterialX GLSL."""
    helper_name = 'mx_metashade_smoothstep_scalar'
    if hasattr(sh, helper_name):
        return getattr(sh, helper_name)

    with sh.function(helper_name, sh.Float)(
        val=sh.Float,
        low=sh.Float,
        high=sh.Float,
    ):
        with sh.if_(sh.val >= sh.high):
            sh.return_(sh.Float(1.0))
        with sh.if_(sh.val <= sh.low):
            sh.return_(sh.Float(0.0))
        sh.return_(sh.val.smoothstep(sh.low, sh.high))

    return getattr(sh, helper_name)


def generate_smoothstep(ctx) -> None:
    """Emit ``ND_smoothstep_*`` overrides across scalar/color/vector types."""
    sh = ctx._sh
    helper = _define_smoothstep_helper(sh)
    for mtlx_type in SMOOTHSTEP_TYPES:
        dtype = resolve_dtype(sh, mtlx_type)
        func_name = f'mx_metashade_smoothstep_{mtlx_type}'
        with sh.function(func_name)(
            in_=dtype,
            low=dtype,
            high=dtype,
            out_=sh.Out(dtype),
        ):
            sh.out_ = apply_per_channel(
                sh,
                mtlx_type,
                lambda val, lo, hi: helper(val=val, low=lo, high=hi),
                sh.in_,
                sh.low,
                sh.high,
            )

        ctx.add_node_impl(
            func_name=func_name,
            mx_doc_string=(
                f'Metashade override for MaterialX smoothstep ({mtlx_type})'
            ),
            nodedef_name=f'ND_smoothstep_{mtlx_type}',
        )


def generate(ctx) -> None:
    """Emit all Color Adjustment stdlib overrides into *ctx*."""
    generate_luminance(ctx)
    generate_rgbtohsv(ctx)
    generate_hsvtorgb(ctx)
    generate_smoothstep(ctx)
