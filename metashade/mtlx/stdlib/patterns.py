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
Single-source Metashade re-implementations of MaterialX stdlib 2D/3D pattern
and flake source-code nodes for both ``genglsl`` and ``genosl``.

Overridden stock NodeDefs (26 total):
- ``ND_ramplr_{float,color3,color4,vector2,vector3,vector4}``
- ``ND_ramptb_{float,color3,color4,vector2,vector3,vector4}``
- ``ND_splitlr_{float,color3,color4,vector2,vector3,vector4}``
- ``ND_splittb_{float,color3,color4,vector2,vector3,vector4}``
- ``ND_flake2d``
- ``ND_flake3d``
"""

from __future__ import annotations

from metashade.mtlx.dtypes import mtlx_to_metashade_dtype
from metashade.mtlx.generate import GeneratorContext

FUNC_PREFIX = 'mx_metashade_'

PATTERN_TYPES: tuple[str, ...] = (
    'float',
    'color3',
    'color4',
    'vector2',
    'vector3',
    'vector4',
)

RAMP_NODES: tuple[str, ...] = ('ramplr', 'ramptb')
SPLIT_NODES: tuple[str, ...] = ('splitlr', 'splittb')
FLAKE_NODES: tuple[str, ...] = ('flake2d', 'flake3d')

OVERRIDDEN_NODEDEFS: tuple[str, ...] = (
    tuple(
        f'ND_{node}_{mtlx_type}'
        for node in (*RAMP_NODES, *SPLIT_NODES)
        for mtlx_type in PATTERN_TYPES
    )
    + tuple(f'ND_{node}' for node in FLAKE_NODES)
)

# MaterialX defines M_PI as 3.1415926535897932 in both genglsl and genosl.
_M_PI = 3.1415926535897932
_TWO_PI = _M_PI * 2.0
_INV_SQRT2 = 0.70710678118654757


def func_name_for_nodedef(nodedef_name: str) -> str:
    """Return the Metashade override function name for a stock ``ND_*`` name."""
    if not nodedef_name.startswith('ND_'):
        raise ValueError(f"Expected 'ND_*' nodedef name, got {nodedef_name!r}")
    return FUNC_PREFIX + nodedef_name.removeprefix('ND_')


def _emit_aastep(sh) -> None:
    """Emit private antialiased step helper matching ``mx_aastep.glsl``."""
    with sh.function(
        '_mx_metashade_aastep',
        sh.Float,
        doc='Antialiased step function using screen-space partial derivatives.',
    )(threshold=sh.Float, value=sh.Float):
        sh.afwidth = sh.Float2((
            sh.value.dfdx(),
            sh.value.dfdy(),
        )).length() * _INV_SQRT2
        sh.return_(sh.value.smoothstep(
            sh.threshold - sh.afwidth,
            sh.threshold + sh.afwidth,
        ))


def _emit_ramp_overloads(
    ctx: GeneratorContext,
    node_name: str,
    axis: str,
    param_a: str,
    param_b: str,
    mix_a: str,
    mix_b: str,
    doc: str,
) -> list[str]:
    """Emit all typed overloads of a 2D bilinear ramp (``ramplr``/``ramptb``)."""
    sh = ctx._sh
    nodedefs: list[str] = []
    for mtlx_type in PATTERN_TYPES:
        dtype = mtlx_to_metashade_dtype(mtlx_type, sh)
        nodedef_name = f'ND_{node_name}_{mtlx_type}'
        func_name = func_name_for_nodedef(nodedef_name)
        params = {
            param_a: dtype,
            param_b: dtype,
            'texcoord': sh.Float2,
            'out_': sh.Out(dtype),
        }
        with sh.function(func_name, doc=doc)(**params):
            coord = getattr(sh.texcoord, axis)
            sh.out_ = coord.clamp(0.0, 1.0).lerp(
                getattr(sh, mix_a),
                getattr(sh, mix_b),
            )
        ctx.add_node_impl(
            func_name=func_name,
            mx_doc_string=doc,
            nodedef_name=nodedef_name,
        )
        nodedefs.append(nodedef_name)
    return nodedefs


def _emit_split_overloads(
    ctx: GeneratorContext,
    node_name: str,
    axis: str,
    param_a: str,
    param_b: str,
    mix_a: str,
    mix_b: str,
    doc: str,
) -> list[str]:
    """Emit all typed overloads of a 2D split matte (``splitlr``/``splittb``)."""
    sh = ctx._sh
    nodedefs: list[str] = []
    for mtlx_type in PATTERN_TYPES:
        dtype = mtlx_to_metashade_dtype(mtlx_type, sh)
        nodedef_name = f'ND_{node_name}_{mtlx_type}'
        func_name = func_name_for_nodedef(nodedef_name)
        params = {
            param_a: dtype,
            param_b: dtype,
            'center': sh.Float,
            'texcoord': sh.Float2,
            'out_': sh.Out(dtype),
        }
        with sh.function(func_name, doc=doc)(**params):
            coord = getattr(sh.texcoord, axis)
            step_weight = sh._mx_metashade_aastep(
                threshold=sh.center,
                value=coord,
            )
            sh.out_ = step_weight.lerp(
                getattr(sh, mix_a),
                getattr(sh, mix_b),
            )
        ctx.add_node_impl(
            func_name=func_name,
            mx_doc_string=doc,
            nodedef_name=nodedef_name,
        )
        nodedefs.append(nodedef_name)
    return nodedefs


def generate_ramps_and_splits(ctx: GeneratorContext) -> list[str]:
    """Generate ``ramplr``, ``ramptb``, ``splitlr``, and ``splittb`` overrides."""
    sh = ctx._sh
    _emit_aastep(sh)

    nodedefs: list[str] = []
    # Note parameter order in stdlib_defs.mtlx:
    # - ramplr / splitlr: (valuel, valuer, ...) mixes valuel -> valuer along x
    # - ramptb / splittb: (valuet, valueb, ...) mixes valueb -> valuet along y
    nodedefs.extend(_emit_ramp_overloads(
        ctx,
        node_name='ramplr',
        axis='x',
        param_a='valuel',
        param_b='valuer',
        mix_a='valuel',
        mix_b='valuer',
        doc='A left-to-right bilinear value ramp.',
    ))
    nodedefs.extend(_emit_ramp_overloads(
        ctx,
        node_name='ramptb',
        axis='y',
        param_a='valuet',
        param_b='valueb',
        mix_a='valueb',
        mix_b='valuet',
        doc='A top-to-bottom bilinear value ramp.',
    ))
    nodedefs.extend(_emit_split_overloads(
        ctx,
        node_name='splitlr',
        axis='x',
        param_a='valuel',
        param_b='valuer',
        mix_a='valuel',
        mix_b='valuer',
        doc='A left-right split matte, split at a specified u value.',
    ))
    nodedefs.extend(_emit_split_overloads(
        ctx,
        node_name='splittb',
        axis='y',
        param_a='valuet',
        param_b='valueb',
        mix_a='valueb',
        mix_b='valuet',
        doc='A top-bottom split matte, split at a specified v value.',
    ))
    return nodedefs


def _cell_noise_ops(ctx: GeneratorContext):
    """Return target-specific cell noise expression builders for genglsl/genosl."""
    sh = ctx._sh
    target = ctx._mx_target_name
    if target == 'genglsl':
        return (
            lambda p: sh.Float(f'mx_cell_noise_float({p})'),
            lambda p, w: sh.Float(f'mx_cell_noise_float(vec4({p}, {w}))'),
            lambda p: sh.Float3(f'mx_cell_noise_vec3({p})'),
            lambda p, w: sh.Float3(f'mx_cell_noise_vec3(vec4({p}, {w}))'),
        )
    if target == 'genosl':
        return (
            lambda p: sh.Float(f'(float)cellnoise(point({p}))'),
            lambda p, w: sh.Float(f'(float)cellnoise(point({p}), {w})'),
            lambda p: sh.Float3(f'(vector)cellnoise(point({p}))'),
            lambda p, w: sh.Float3(f'(vector)cellnoise(point({p}), {w})'),
        )
    raise ValueError(f"Unsupported MaterialX target for flake noise: {target!r}")


def _emit_flake_helpers(ctx: GeneratorContext) -> None:
    """Emit shared flake rotation, density curve, and 3D cellular flake helpers."""
    sh = ctx._sh
    (
        cell_noise_float3,
        cell_noise_float4,
        cell_noise_vec3_3,
        cell_noise_vec3_4,
    ) = _cell_noise_ops(ctx)

    # "Fast Random Rotation Matrices" by James Arvo, Graphics Gems 3, p. 117.
    # Written with explicit scalar row dot products so both GLSL and OSL share
    # identical column-major matrix-vector math without requiring OSL mat3.
    with sh.function(
        '_mx_metashade_rotate_flake',
        sh.Float3,
        doc='"Fast Random Rotation Matrices" by James Arvo, Graphics Gems 3, p. 117.',
    )(p=sh.Float3, i=sh.Float3):
        sh.theta = sh.Float(_TWO_PI) * sh.i.x
        sh.phi = sh.Float(_TWO_PI) * sh.i.y
        sh.z = sh.i.z * 2.0

        sh.r = sh.z.sqrt()
        sh.vx = sh.phi.sin() * sh.r
        sh.vy = sh.phi.cos() * sh.r
        sh.vz = (sh.Float(2.0) - sh.z).sqrt()

        sh.s_theta = sh.theta.sin()
        sh.c_theta = sh.theta.cos()
        sh.sx = sh.vx * sh.c_theta - sh.vy * sh.s_theta
        sh.sy = sh.vx * sh.s_theta + sh.vy * sh.c_theta

        sh.return_(sh.Float3((
            (sh.vx * sh.sx - sh.c_theta) * sh.p.x
            + (sh.vy * sh.sx + sh.s_theta) * sh.p.y
            + (sh.vz * sh.sx) * sh.p.z,
            (sh.vx * sh.sy - sh.s_theta) * sh.p.x
            + (sh.vy * sh.sy - sh.c_theta) * sh.p.y
            + (sh.vz * sh.sy) * sh.p.z,
            (sh.vx * sh.vz) * sh.p.x
            + (sh.vy * sh.vz) * sh.p.y
            + (sh.Float(1.0) - sh.z) * sh.p.z,
        )))

    with sh.function(
        '_mx_metashade_flake_density_to_probability',
        sh.Float,
        doc='Compute a flake probability for a given flake coverage density x.',
    )(x=sh.Float):
        sh.xx = sh.x * sh.x
        sh.num = sh.Float(-26.19771808) * sh.xx + sh.Float(26.39663835) * sh.x
        sh.den = (
            sh.Float(85.53857017) * sh.xx * sh.x
            + sh.Float(-102.35069432) * sh.xx
            + sh.Float(-101.42634862) * sh.x
            + 118.45082288
        )
        sh.return_(sh.num / sh.den)

    # Parameter ``normal_`` avoids colliding with OSL's reserved ``normal`` type.
    with sh.function(
        '_mx_metashade_flake',
        doc='3D procedural flake pattern core shared by flake2d and flake3d.',
    )(
        size=sh.Float,
        roughness=sh.Float,
        coverage=sh.Float,
        position=sh.Float3,
        normal_=sh.Float3,
        tangent=sh.Float3,
        bitangent=sh.Float3,
        id=sh.Out(sh.Int),
        rand=sh.Out(sh.Float),
        presence=sh.Out(sh.Float),
        flakenormal=sh.Out(sh.Float3),
    ):
        sh.probability = sh._mx_metashade_flake_density_to_probability(
            x=sh.coverage.clamp(0.0, 1.0)
        )
        sh.flake_diameter = sh.Float(1.5) / sh.Float(3.0).sqrt()

        sh.scaled_pos = sh.position / sh.Float3(sh.size)
        sh.base_pos = sh.scaled_pos.floor()

        sh.flake_priority = sh.Float(0.0)
        sh.flake_cell = sh.Float3(0.0)

        # Examine the 3x3x3 neighborhood of cells around the sample position,
        # selecting the highest-priority overlapping flake.
        with sh.for_(i=(-1, 2)):
            with sh.for_(j=(-1, 2)):
                with sh.for_(k=(-1, 2)):
                    sh.cell_pos = sh.base_pos + sh.Float3((
                        sh.i.to_float(),
                        sh.j.to_float(),
                        sh.k.to_float(),
                    ))
                    sh.pp = sh.scaled_pos - sh.cell_pos - sh.Float3(0.5)
                    with sh.if_(
                        sh.pp.dot(sh.pp)
                        < sh.flake_diameter * sh.flake_diameter * 3.0
                    ):
                        sh.cell_prob = cell_noise_float3(sh.cell_pos)
                        with sh.if_(sh.cell_prob <= sh.probability):
                            sh.priority = cell_noise_float4(sh.cell_pos, 3.0)
                            with sh.if_(sh.priority >= sh.flake_priority):
                                sh.rot = cell_noise_vec3_3(sh.cell_pos)
                                sh.pp = sh._mx_metashade_rotate_flake(
                                    p=sh.pp,
                                    i=sh.rot,
                                )
                                with sh.if_(
                                    sh.pp.x.abs() <= sh.flake_diameter
                                ):
                                    with sh.if_(
                                        sh.pp.y.abs() <= sh.flake_diameter
                                    ):
                                        with sh.if_(
                                            sh.pp.z.abs() <= sh.flake_diameter
                                        ):
                                            sh.flake_priority = sh.priority
                                            sh.flake_cell = sh.cell_pos

        with sh.if_(sh.flake_priority <= 0.0):
            sh.id = 0
            sh.rand = 0.0
            sh.presence = 0.0
            sh.flakenormal = sh.normal_
            sh.return_()

        # Create a flake normal by importance sampling a GGX microfacet
        # distribution with the given roughness.
        sh.flake_noise = cell_noise_vec3_4(sh.flake_cell, 2.0)
        sh.xi0 = sh.flake_noise.x
        sh.xi1 = sh.flake_noise.y

        sh.rand = sh.flake_noise.z
        # 2^24 - 1 is exact in float32, keeping id stable across precisions.
        sh.id = (sh.rand * 16777215.0).to_int()
        sh.presence = sh.flake_priority

        sh.phi = sh.Float(_TWO_PI) * sh.xi0
        sh.tan_theta = (
            sh.roughness * sh.roughness * sh.xi1.sqrt()
            / (sh.Float(1.0) - sh.xi1).sqrt()
        )
        sh.sin_theta = (
            sh.tan_theta / (sh.Float(1.0) + sh.tan_theta * sh.tan_theta).sqrt()
        )
        sh.cos_theta = (sh.Float(1.0) - sh.sin_theta * sh.sin_theta).sqrt()

        sh.flakenormal = (
            sh.tangent * sh.phi.cos() * sh.sin_theta
            + sh.bitangent * sh.phi.sin() * sh.sin_theta
            + sh.normal_ * sh.cos_theta
        ).normalize()


def generate_flakes(
    ctx: GeneratorContext,
    emit_includes: bool = True,
) -> list[str]:
    """Generate ``flake2d`` and ``flake3d`` overrides."""
    sh = ctx._sh
    if emit_includes and ctx._mx_target_name == 'genglsl':
        sh.include('libraries/stdlib/genglsl/lib/mx_noise.glsl')

    _emit_flake_helpers(ctx)

    nodedefs: list[str] = []

    flake2d_func = func_name_for_nodedef('ND_flake2d')
    flake2d_doc = '2D flake pattern generator.'
    with sh.function(flake2d_func, doc=flake2d_doc)(
        size=sh.Float,
        roughness=sh.Float,
        coverage=sh.Float,
        texcoord=sh.Float2,
        normal_=sh.Float3,
        tangent=sh.Float3,
        bitangent=sh.Float3,
        id=sh.Out(sh.Int),
        rand=sh.Out(sh.Float),
        presence=sh.Out(sh.Float),
        flakenormal=sh.Out(sh.Float3),
    ):
        sh.position = sh.Float3((sh.texcoord.x, sh.texcoord.y, 0.0))
        sh._mx_metashade_flake(
            size=sh.size,
            roughness=sh.roughness,
            coverage=sh.coverage,
            position=sh.position,
            normal_=sh.normal_,
            tangent=sh.tangent,
            bitangent=sh.bitangent,
            id=sh.id,
            rand=sh.rand,
            presence=sh.presence,
            flakenormal=sh.flakenormal,
        )
    ctx.add_node_impl(
        func_name=flake2d_func,
        mx_doc_string=flake2d_doc,
        nodedef_name='ND_flake2d',
    )
    nodedefs.append('ND_flake2d')

    flake3d_func = func_name_for_nodedef('ND_flake3d')
    flake3d_doc = '3D flake pattern generator.'
    with sh.function(flake3d_func, doc=flake3d_doc)(
        size=sh.Float,
        roughness=sh.Float,
        coverage=sh.Float,
        position=sh.Float3,
        normal_=sh.Float3,
        tangent=sh.Float3,
        bitangent=sh.Float3,
        id=sh.Out(sh.Int),
        rand=sh.Out(sh.Float),
        presence=sh.Out(sh.Float),
        flakenormal=sh.Out(sh.Float3),
    ):
        sh._mx_metashade_flake(
            size=sh.size,
            roughness=sh.roughness,
            coverage=sh.coverage,
            position=sh.position,
            normal_=sh.normal_,
            tangent=sh.tangent,
            bitangent=sh.bitangent,
            id=sh.id,
            rand=sh.rand,
            presence=sh.presence,
            flakenormal=sh.flakenormal,
        )
    ctx.add_node_impl(
        func_name=flake3d_func,
        mx_doc_string=flake3d_doc,
        nodedef_name='ND_flake3d',
    )
    nodedefs.append('ND_flake3d')

    return nodedefs


def generate_patterns(ctx: GeneratorContext) -> list[str]:
    """Generate all Track 1 MaterialX stdlib pattern & flake overrides.

    Emits ``#include`` directives at the top of the file (for GLSL), followed
    by all ramp/split overloads (24 NodeDefs) and flake2d/flake3d (2 NodeDefs).
    """
    if ctx._mx_target_name == 'genglsl':
        ctx._sh.include('libraries/stdlib/genglsl/lib/mx_noise.glsl')

    nodedefs: list[str] = []
    nodedefs.extend(generate_ramps_and_splits(ctx))
    nodedefs.extend(generate_flakes(ctx, emit_includes=False))
    return nodedefs
