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
MaterialX ``stdlib`` Compositing source-code node overrides in Metashade.

Generates single-source ``genglsl`` and ``genosl`` implementations targeting
stock MaterialX ``ND_*`` nodedefs:
- ``burn`` (``float``, ``color3``, ``color4``)
- ``dodge`` (``float``, ``color3``, ``color4``)
- ``disjointover`` (``color4``)
- ``premult`` (``color4``)
- ``unpremult`` (``color4``)
"""

from __future__ import annotations

from metashade.mtlx.stdlib import (
    FLOAT_EPS,
    apply_per_channel,
    resolve_dtype,
)

BLEND_TYPES = ('float', 'color3', 'color4')

NODEDEFS = (
    tuple(f'ND_burn_{t}' for t in BLEND_TYPES)
    + tuple(f'ND_dodge_{t}' for t in BLEND_TYPES)
    + (
        'ND_disjointover_color4',
        'ND_premult_color4',
        'ND_unpremult_color4',
    )
)


def _define_burn_helper(sh):
    """Define guarded scalar burn helper matching MaterialX stdlib."""
    helper_name = 'mx_metashade_burn_scalar'
    if hasattr(sh, helper_name):
        return getattr(sh, helper_name)

    with sh.function(helper_name, sh.Float)(
        fg=sh.Float,
        bg=sh.Float,
        mixval=sh.Float,
    ):
        with sh.if_(sh.fg.abs() < FLOAT_EPS):
            sh.return_(sh.Float(0.0))
        sh.return_(
            sh.mixval * (sh.Float(1.0) - (sh.Float(1.0) - sh.bg) / sh.fg)
            + (sh.Float(1.0) - sh.mixval) * sh.bg
        )

    return getattr(sh, helper_name)


def _define_dodge_helper(sh):
    """Define guarded scalar dodge helper matching MaterialX stdlib."""
    helper_name = 'mx_metashade_dodge_scalar'
    if hasattr(sh, helper_name):
        return getattr(sh, helper_name)

    with sh.function(helper_name, sh.Float)(
        fg=sh.Float,
        bg=sh.Float,
        mixval=sh.Float,
    ):
        sh.one_minus_fg = sh.Float(1.0) - sh.fg
        with sh.if_(sh.one_minus_fg.abs() < FLOAT_EPS):
            sh.return_(sh.Float(0.0))
        sh.return_(
            sh.mixval * (sh.bg / sh.one_minus_fg)
            + (sh.Float(1.0) - sh.mixval) * sh.bg
        )

    return getattr(sh, helper_name)


def _generate_blend_op(ctx, op_name: str, define_helper) -> None:
    """Emit ``float``/``color3``/``color4`` overloads for a blend operator."""
    sh = ctx._sh
    helper = define_helper(sh)
    for mtlx_type in BLEND_TYPES:
        dtype = resolve_dtype(sh, mtlx_type)
        func_name = f'mx_metashade_{op_name}_{mtlx_type}'
        with sh.function(func_name)(
            fg=dtype,
            bg=dtype,
            mixval=sh.Float,
            out_=sh.Out(dtype),
        ):
            sh.out_ = apply_per_channel(
                sh,
                mtlx_type,
                lambda f, b: helper(fg=f, bg=b, mixval=sh.mixval),
                sh.fg,
                sh.bg,
            )

        ctx.add_node_impl(
            func_name=func_name,
            mx_doc_string=(
                f'Metashade override for MaterialX {op_name} ({mtlx_type})'
            ),
            nodedef_name=f'ND_{op_name}_{mtlx_type}',
        )


def generate_burn(ctx) -> None:
    """Emit ``ND_burn_{float,color3,color4}`` overrides into *ctx*."""
    _generate_blend_op(ctx, 'burn', _define_burn_helper)


def generate_dodge(ctx) -> None:
    """Emit ``ND_dodge_{float,color3,color4}`` overrides into *ctx*."""
    _generate_blend_op(ctx, 'dodge', _define_dodge_helper)


def generate_disjointover(ctx) -> None:
    """Emit ``ND_disjointover_color4`` override into *ctx*."""
    sh = ctx._sh
    func_name = 'mx_metashade_disjointover_color4'
    with sh.function(func_name)(
        fg=sh.RgbaF,
        bg=sh.RgbaF,
        mixval=sh.Float,
        out_=sh.Out(sh.RgbaF),
    ):
        sh.summed_alpha = sh.fg.a + sh.bg.a
        sh.res_rgb = sh.RgbF(0.0)
        with sh.if_(sh.summed_alpha <= 1.0):
            sh.res_rgb = sh.fg.rgb + sh.bg.rgb
        with sh.else_():
            with sh.if_(sh.bg.a.abs() < FLOAT_EPS):
                sh.res_rgb = sh.RgbF(0.0)
            with sh.else_():
                sh.x = (sh.Float(1.0) - sh.fg.a) / sh.bg.a
                sh.res_rgb = sh.fg.rgb + sh.bg.rgb * sh.x
        sh.res_a = sh.summed_alpha.min(1.0)
        sh.one_minus_mix = sh.Float(1.0) - sh.mixval
        sh.out_ = sh.RgbaF(
            rgb=sh.res_rgb * sh.mixval + sh.one_minus_mix * sh.bg.rgb,
            a=sh.res_a * sh.mixval + sh.one_minus_mix * sh.bg.a,
        )

    ctx.add_node_impl(
        func_name=func_name,
        mx_doc_string=(
            'Metashade override for MaterialX disjointover (color4)'
        ),
        nodedef_name='ND_disjointover_color4',
    )


def generate_premult(ctx) -> None:
    """Emit ``ND_premult_color4`` override into *ctx*."""
    sh = ctx._sh
    func_name = 'mx_metashade_premult_color4'
    with sh.function(func_name)(
        in_=sh.RgbaF,
        out_=sh.Out(sh.RgbaF),
    ):
        sh.out_ = sh.RgbaF(rgb=sh.in_.rgb * sh.in_.a, a=sh.in_.a)

    ctx.add_node_impl(
        func_name=func_name,
        mx_doc_string='Metashade override for MaterialX premult (color4)',
        nodedef_name='ND_premult_color4',
    )


def generate_unpremult(ctx) -> None:
    """Emit ``ND_unpremult_color4`` override into *ctx*."""
    sh = ctx._sh
    func_name = 'mx_metashade_unpremult_color4'
    with sh.function(func_name)(
        in_=sh.RgbaF,
        out_=sh.Out(sh.RgbaF),
    ):
        with sh.if_(sh.in_.a == 0.0):
            sh.out_ = sh.in_
        with sh.else_():
            sh.out_ = sh.RgbaF(rgb=sh.in_.rgb / sh.in_.a, a=sh.in_.a)

    ctx.add_node_impl(
        func_name=func_name,
        mx_doc_string='Metashade override for MaterialX unpremult (color4)',
        nodedef_name='ND_unpremult_color4',
    )


def generate(ctx) -> None:
    """Emit all Compositing stdlib overrides into *ctx*."""
    generate_burn(ctx)
    generate_dodge(ctx)
    generate_disjointover(ctx)
    generate_premult(ctx)
    generate_unpremult(ctx)
