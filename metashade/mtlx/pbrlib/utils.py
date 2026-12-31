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
Single-source Metashade re-implementations of MaterialX ``pbrlib``
pure-math utility nodes (non-BSDF/EDF/VDF).

Emits in-place ``impl_only=True`` overrides targeting the stock MaterialX
``ND_*`` nodedefs for both ``genglsl`` and ``genosl``:

- ``ND_artistic_ior``
- ``ND_blackbody``
- ``ND_roughness_anisotropy``
- ``ND_roughness_dual``
- ``ND_deon_hair_absorption_from_melanin``
- ``ND_chiang_hair_absorption_from_color``
- ``ND_chiang_hair_roughness``
"""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Callable

from metashade.mtlx.generate import GeneratorContext

# Matches MaterialX's `#define M_FLOAT_EPS 1e-8` across GLSL and OSL.
_FLOAT_EPS = 1e-8


@dataclass(frozen=True)
class NodeOverride:
    """Descriptor for a stock MaterialX ``pbrlib`` utility override."""
    nodedef_name: str
    func_name: str
    doc: str
    emit: Callable


def emit_artistic_ior(sh, func_name: str = 'mx_metashade_artistic_ior'):
    """Emit ``artistic_ior`` (Gulbrandsen 2014 artistic metallic Fresnel)."""
    with sh.function(
        func_name,
        doc=(
            'Converts artistic parameterization reflectivity and edge_color '
            'to complex IOR values (Gulbrandsen 2014).'
        ),
    )(
        reflectivity=sh.RgbF,
        edge_color=sh.RgbF,
        ior=sh.Out(sh.RgbF),
        extinction=sh.Out(sh.RgbF),
    ):
        sh.one = sh.RgbF(1.0)
        sh.r = sh.reflectivity.clamp(0.0, 0.99)
        sh.g = sh.edge_color.clamp(0.0, 1.0)
        sh.r_sqrt = sh.r.sqrt()
        sh.n_min = (sh.one - sh.r) / (sh.one + sh.r)
        sh.n_max = (sh.one + sh.r_sqrt) / (sh.one - sh.r_sqrt)
        sh.n = sh.g.lerp(sh.n_max, sh.n_min)
        sh.ior = sh.n

        sh.np1 = sh.n + sh.one
        sh.nm1 = sh.n - sh.one
        sh.k2 = (
            (sh.np1 * sh.np1 * sh.r) - (sh.nm1 * sh.nm1)
        ) / (sh.one - sh.r)
        sh.k2 = sh.k2.max(sh.RgbF(0.0))
        sh.extinction = sh.k2.sqrt()


def emit_blackbody(sh, func_name: str = 'mx_metashade_blackbody'):
    """Emit ``blackbody`` (Kang et al. 2002 Planckian locus + XYZ->Rec.709)."""
    with sh.function(
        func_name,
        doc=(
            'Returns the radiant emittance chromaticity of a blackbody '
            'radiator at the given temperature in Kelvin.'
        ),
    )(
        temperature=sh.Float,
        result=sh.Out(sh.RgbF),
    ):
        sh.temp = sh.temperature.clamp(800.0, 25000.0)
        sh.t = sh.Float(1000.0) / sh.temp
        sh.t2 = sh.t * sh.t
        sh.t3 = sh.t2 * sh.t

        sh.xc = sh.Float(0.0)
        with sh.if_(sh.temp < 4000.0):
            sh.xc = (
                sh.Float(-0.2661239) * sh.t3
                - sh.Float(0.2343580) * sh.t2
                + sh.Float(0.8776956) * sh.t
                + 0.179910
            )
        with sh.else_():
            sh.xc = (
                sh.Float(-3.0258469) * sh.t3
                + sh.Float(2.1070379) * sh.t2
                + sh.Float(0.2226347) * sh.t
                + 0.240390
            )

        sh.xc2 = sh.xc * sh.xc
        sh.xc3 = sh.xc2 * sh.xc

        sh.yc = sh.Float(0.0)
        with sh.if_(sh.temp < 2222.0):
            sh.yc = (
                sh.Float(-1.1063814) * sh.xc3
                - sh.Float(1.34811020) * sh.xc2
                + sh.Float(2.18555832) * sh.xc
                - 0.20219683
            )
        with sh.else_():
            with sh.if_(sh.temp < 4000.0):
                sh.yc = (
                    sh.Float(-0.9549476) * sh.xc3
                    - sh.Float(1.37418593) * sh.xc2
                    + sh.Float(2.09137015) * sh.xc
                    - 0.16748867
                )
            with sh.else_():
                sh.yc = (
                    sh.Float(3.0817580) * sh.xc3
                    - sh.Float(5.87338670) * sh.xc2
                    + sh.Float(3.75112997) * sh.xc
                    - 0.37001483
                )

        with sh.if_(sh.yc <= 0.0):
            sh.result = sh.RgbF(1.0)
            sh.return_()

        sh.X = sh.xc / sh.yc
        sh.Z = (sh.Float(1.0) - sh.xc - sh.yc) / sh.yc

        # CIE XYZ to linear Rec.709 RGB (with Y = 1.0)
        sh.rgb = sh.RgbF((
            sh.Float(3.2406) * sh.X - 1.5372 - sh.Float(0.4986) * sh.Z,
            sh.Float(-0.9689) * sh.X + 1.8758 + sh.Float(0.0415) * sh.Z,
            sh.Float(0.0557) * sh.X - 0.2040 + sh.Float(1.0570) * sh.Z,
        ))
        sh.result = sh.rgb.max(sh.RgbF(0.0))


def emit_roughness_anisotropy(
    sh, func_name: str = 'mx_metashade_roughness_anisotropy'
):
    """Emit ``roughness_anisotropy``."""
    with sh.function(
        func_name,
        doc=(
            'Calculates anisotropic surface roughness from scalar '
            'roughness and anisotropy.'
        ),
    )(
        roughness=sh.Float,
        anisotropy=sh.Float,
        result=sh.Out(sh.Float2),
    ):
        sh.roughness_sqr = (sh.roughness * sh.roughness).clamp(_FLOAT_EPS, 1.0)
        with sh.if_(sh.anisotropy > 0.0):
            sh.aspect = (
                sh.Float(1.0) - sh.anisotropy.clamp(0.0, 0.98)
            ).sqrt()
            sh.result.x = (sh.roughness_sqr / sh.aspect).min(1.0)
            sh.result.y = sh.roughness_sqr * sh.aspect
        with sh.else_():
            sh.result.x = sh.roughness_sqr
            sh.result.y = sh.roughness_sqr


def emit_roughness_dual(sh, func_name: str = 'mx_metashade_roughness_dual'):
    """Emit ``roughness_dual``."""
    with sh.function(
        func_name,
        doc=(
            'Calculates anisotropic surface roughness from dual '
            'surface roughness.'
        ),
    )(
        roughness=sh.Float2,
        result=sh.Out(sh.Float2),
    ):
        sh.rx = (sh.roughness.x * sh.roughness.x).clamp(_FLOAT_EPS, 1.0)
        sh.result.x = sh.rx
        with sh.if_(sh.roughness.y < 0.0):
            sh.result.y = sh.rx
        with sh.else_():
            sh.result.y = (
                sh.roughness.y * sh.roughness.y
            ).clamp(_FLOAT_EPS, 1.0)


def emit_deon_hair_absorption_from_melanin(
    sh, func_name: str = 'mx_metashade_deon_hair_absorption_from_melanin'
):
    """Emit ``deon_hair_absorption_from_melanin`` (d'Eon et al. 2011)."""
    with sh.function(
        func_name,
        doc='Calculates hair absorption from melanin parameters.',
    )(
        melanin_concentration=sh.Float,
        melanin_redness=sh.Float,
        eumelanin_color=sh.RgbF,
        pheomelanin_color=sh.RgbF,
        absorption=sh.Out(sh.Float3),
    ):
        sh.melanin = -(
            (sh.Float(1.0) - sh.melanin_concentration).max(0.0001).log()
        )
        sh.eumelanin = sh.melanin * (sh.Float(1.0) - sh.melanin_redness)
        sh.pheomelanin = sh.melanin * sh.melanin_redness
        sh.eu_abs = -sh.eumelanin_color.log()
        sh.ph_abs = -sh.pheomelanin_color.log()
        sh.raw = (
            sh.eumelanin * sh.eu_abs + sh.pheomelanin * sh.ph_abs
        ).max(sh.RgbF(0.0))
        sh.absorption = sh.Float3((sh.raw.r, sh.raw.g, sh.raw.b))


def emit_chiang_hair_absorption_from_color(
    sh, func_name: str = 'mx_metashade_chiang_hair_absorption_from_color'
):
    """Emit ``chiang_hair_absorption_from_color`` (Chiang et al. 2016)."""
    with sh.function(
        func_name,
        doc='Calculates hair absorption from a color and azimuthal roughness.',
    )(
        # Named `in_color` instead of `color` to avoid OSL's `color` keyword.
        in_color=sh.RgbF,
        azimuthal_roughness=sh.Float,
        absorption=sh.Out(sh.Float3),
    ):
        sh.b2 = sh.azimuthal_roughness * sh.azimuthal_roughness
        sh.b4 = sh.b2 * sh.b2
        sh.b_fac = (
            sh.Float(5.969)
            - sh.Float(0.215) * sh.azimuthal_roughness
            + sh.Float(2.532) * sh.b2
            - sh.Float(10.73) * sh.b2 * sh.azimuthal_roughness
            + sh.Float(5.574) * sh.b4
            + sh.Float(0.245) * sh.b4 * sh.azimuthal_roughness
        )
        sh.clamped = sh.in_color.max(sh.RgbF(0.001)).min(sh.RgbF(1.0))
        sh.sigma = sh.clamped.log() / sh.b_fac
        sh.sigma2 = sh.sigma * sh.sigma
        sh.absorption = sh.Float3((sh.sigma2.r, sh.sigma2.g, sh.sigma2.b))


def emit_chiang_hair_roughness(
    sh, func_name: str = 'mx_metashade_chiang_hair_roughness'
):
    """Emit ``chiang_hair_roughness`` (Chiang et al. 2016)."""
    with sh.function(
        func_name,
        doc='Calculates hair roughness for R, TT, and TRT lobes.',
    )(
        longitudinal=sh.Float,
        azimuthal=sh.Float,
        scale_TT=sh.Float,
        scale_TRT=sh.Float,
        roughness_R=sh.Out(sh.Float2),
        roughness_TT=sh.Out(sh.Float2),
        roughness_TRT=sh.Out(sh.Float2),
    ):
        sh.lr = sh.longitudinal.clamp(0.001, 1.0)
        sh.ar = sh.azimuthal.clamp(0.001, 1.0)

        # Longitudinal variance
        sh.v = (
            sh.Float(0.726) * sh.lr
            + sh.Float(0.812) * sh.lr * sh.lr
            + sh.Float(3.7) * sh.lr.pow(20.0)
        )
        sh.v = sh.v * sh.v

        # Azimuthal logistic scale
        sh.s = (
            sh.Float(0.265) * sh.ar
            + sh.Float(1.194) * sh.ar * sh.ar
            + sh.Float(5.372) * sh.ar.pow(22.0)
        )

        sh.roughness_R = sh.Float2((sh.v, sh.s))
        sh.roughness_TT = sh.Float2((sh.v * sh.scale_TT * sh.scale_TT, sh.s))
        sh.roughness_TRT = sh.Float2(
            (sh.v * sh.scale_TRT * sh.scale_TRT, sh.s)
        )


OVERRIDES: tuple[NodeOverride, ...] = (
    NodeOverride(
        nodedef_name='ND_artistic_ior',
        func_name='mx_metashade_artistic_ior',
        doc=(
            'Metashade override for ND_artistic_ior: converts artistic '
            'reflectivity and edge_color to complex IOR.'
        ),
        emit=emit_artistic_ior,
    ),
    NodeOverride(
        nodedef_name='ND_blackbody',
        func_name='mx_metashade_blackbody',
        doc=(
            'Metashade override for ND_blackbody: returns blackbody '
            'radiant emittance chromaticity.'
        ),
        emit=emit_blackbody,
    ),
    NodeOverride(
        nodedef_name='ND_roughness_anisotropy',
        func_name='mx_metashade_roughness_anisotropy',
        doc=(
            'Metashade override for ND_roughness_anisotropy: computes '
            'anisotropic surface roughness.'
        ),
        emit=emit_roughness_anisotropy,
    ),
    NodeOverride(
        nodedef_name='ND_roughness_dual',
        func_name='mx_metashade_roughness_dual',
        doc=(
            'Metashade override for ND_roughness_dual: computes '
            'dual surface roughness.'
        ),
        emit=emit_roughness_dual,
    ),
    NodeOverride(
        nodedef_name='ND_deon_hair_absorption_from_melanin',
        func_name='mx_metashade_deon_hair_absorption_from_melanin',
        doc=(
            'Metashade override for ND_deon_hair_absorption_from_melanin: '
            'computes hair absorption from melanin.'
        ),
        emit=emit_deon_hair_absorption_from_melanin,
    ),
    NodeOverride(
        nodedef_name='ND_chiang_hair_absorption_from_color',
        func_name='mx_metashade_chiang_hair_absorption_from_color',
        doc=(
            'Metashade override for ND_chiang_hair_absorption_from_color: '
            'computes hair absorption from color.'
        ),
        emit=emit_chiang_hair_absorption_from_color,
    ),
    NodeOverride(
        nodedef_name='ND_chiang_hair_roughness',
        func_name='mx_metashade_chiang_hair_roughness',
        doc=(
            'Metashade override for ND_chiang_hair_roughness: computes '
            'hair roughness for R, TT, and TRT lobes.'
        ),
        emit=emit_chiang_hair_roughness,
    ),
)


def generate(ctx: GeneratorContext) -> list[str]:
    """Emit all ``pbrlib`` pure-math utility overrides into *ctx*.

    Args:
        ctx: An entered :class:`GlslGeneratorContext` or
             :class:`OslGeneratorContext` (typically with ``impl_only=True``).

    Returns:
        List of overridden MaterialX ``ND_*`` nodedef names.
    """
    sh = ctx._sh
    overridden: list[str] = []
    for override in OVERRIDES:
        override.emit(sh, func_name=override.func_name)
        ctx.add_node_impl(
            func_name=override.func_name,
            mx_doc_string=override.doc,
            nodedef_name=override.nodedef_name,
        )
        overridden.append(override.nodedef_name)
    return overridden
