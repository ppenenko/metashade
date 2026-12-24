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
Periodic Perlin noise matching Open Shading Language's ``pnoise`` and
``psnoise``.

On OSL targets, delegates directly to OSL's built-in ``pnoise(...)`` and
``psnoise(...)`` functions.  On GLSL and HLSL targets, emits a port of OSL's
``PeriodicNoise`` / ``PeriodicSNoise`` implementation
(``src/include/OSL/oslnoise.h``) using Bob Jenkins ``bjfinal`` lattice hashing.
"""

from metashade.modules import export
from metashade.std.procedural import _bjhash

# Experimental Perlin gradient scale factors from OSL's ``oslnoise.h``
# (``scale2`` and ``scale3``).
_PERLIN_SCALE_2D = 0.6616
_PERLIN_SCALE_3D = 0.9820


def _fade(t):
    """Perlin quintic fade curve: ``6t^5 - 15t^4 + 10t^3``."""
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _wrap_axis(sh, coord, period_comp, axis: str):
    """Compute wrapped periodic lattice indices ``(u0, u1)`` as ``UInt`` and
    fractional offset ``f`` for one axis, matching OSL's
    ``HashScalarPeriodic`` and ``floorfrac``.
    """
    p_name = f'p{axis}'
    floor_name = f'floor_{axis}'
    f_name = f'f{axis}'
    i_name = f'i{axis}'
    r_name = f'r{axis}'
    next_name = f'r{axis}1'
    u0_name = f'{axis}0'
    u1_name = f'{axis}1'

    setattr(sh, p_name, period_comp.floor().static_cast(sh.Int))
    p_var = getattr(sh, p_name)
    with sh.if_(p_var < 1):
        setattr(sh, p_name, 1)

    setattr(sh, floor_name, coord.floor())
    floor_var = getattr(sh, floor_name)
    setattr(sh, f_name, coord - floor_var)

    # Non-negative Euclidean modulo matching OSL's imod(ifloor(coord), p).
    setattr(sh, i_name, floor_var.static_cast(sh.Int))
    i_var = getattr(sh, i_name)
    setattr(sh, r_name, i_var - (i_var / p_var) * p_var)
    r_var = getattr(sh, r_name)
    with sh.if_(r_var < 0):
        r_var += p_var

    setattr(sh, next_name, r_var + 1)
    next_var = getattr(sh, next_name)
    with sh.if_(next_var >= p_var):
        setattr(sh, next_name, 0)

    setattr(sh, u0_name, r_var.bit_cast(sh.UInt))
    setattr(sh, u1_name, next_var.bit_cast(sh.UInt))

    return getattr(sh, u0_name), getattr(sh, u1_name), getattr(sh, f_name)


def _pnoise2d_impl(sh, texcoord, period, signed: bool) -> None:
    """Shared GLSL/HLSL implementation of 2D periodic Perlin noise."""
    x0, x1, fx = _wrap_axis(sh, texcoord.x, period.x, 'x')
    y0, y1, fy = _wrap_axis(sh, texcoord.y, period.y, 'y')

    sh.u = _fade(fx)
    sh.v = _fade(fy)

    seed = _bjhash.inthash_seed(2)
    sh.total = sh.Float(0.0)

    with sh.for_(oy=2):
        sh.cy = y0
        sh.dy = fy
        sh.wy = sh.Float(1.0) - sh.v
        with sh.if_(sh.oy != 0):
            sh.cy = y1
            sh.dy = fy - 1.0
            sh.wy = sh.v

        with sh.for_(ox=2):
            sh.cx = x0
            sh.dx = fx
            sh.wx = sh.Float(1.0) - sh.u
            with sh.if_(sh.ox != 0):
                sh.cx = x1
                sh.dx = fx - 1.0
                sh.wx = sh.u

            sh.a = sh.UInt(seed) + sh.cx
            sh.b = sh.UInt(seed) + sh.cy
            sh.c = sh.UInt(seed)
            _bjhash.bjfinal(sh.a, sh.b, sh.c)

            # 8 gradient directions (+-1, +-2) and (+-2, +-1)
            sh.h = sh.c & 7
            sh.gu = sh.dx
            sh.gv = sh.dy
            with sh.if_(sh.h >= 4):
                sh.gu = sh.dy
                sh.gv = sh.dx
            sh.gv *= 2.0
            with sh.if_((sh.h & 1) != 0):
                sh.gu = -sh.gu
            with sh.if_((sh.h & 2) != 0):
                sh.gv = -sh.gv

            sh.total += (sh.wx * sh.wy) * (sh.gu + sh.gv)

    sh.result = sh.total * _PERLIN_SCALE_2D
    if signed:
        sh.return_(sh.result)
    else:
        sh.return_((sh.result + 1.0) * 0.5)


def _pnoise3d_impl(sh, position, period, signed: bool) -> None:
    """Shared GLSL/HLSL implementation of 3D periodic Perlin noise."""
    x0, x1, fx = _wrap_axis(sh, position.x, period.x, 'x')
    y0, y1, fy = _wrap_axis(sh, position.y, period.y, 'y')
    z0, z1, fz = _wrap_axis(sh, position.z, period.z, 'z')

    sh.u = _fade(fx)
    sh.v = _fade(fy)
    sh.w = _fade(fz)

    seed = _bjhash.inthash_seed(3)
    sh.total = sh.Float(0.0)

    with sh.for_(oz=2):
        sh.cz = z0
        sh.dz = fz
        sh.wz = sh.Float(1.0) - sh.w
        with sh.if_(sh.oz != 0):
            sh.cz = z1
            sh.dz = fz - 1.0
            sh.wz = sh.w

        with sh.for_(oy=2):
            sh.cy = y0
            sh.dy = fy
            sh.wy = sh.Float(1.0) - sh.v
            with sh.if_(sh.oy != 0):
                sh.cy = y1
                sh.dy = fy - 1.0
                sh.wy = sh.v

            sh.wyz = sh.wy * sh.wz

            with sh.for_(ox=2):
                sh.cx = x0
                sh.dx = fx
                sh.wx = sh.Float(1.0) - sh.u
                with sh.if_(sh.ox != 0):
                    sh.cx = x1
                    sh.dx = fx - 1.0
                    sh.wx = sh.u

                sh.a = sh.UInt(seed) + sh.cx
                sh.b = sh.UInt(seed) + sh.cy
                sh.c = sh.UInt(seed) + sh.cz
                _bjhash.bjfinal(sh.a, sh.b, sh.c)

                # 12 cube-edge gradient directions (duplicated to 16 via hash & 15)
                sh.h = sh.c & 15
                sh.gu = sh.dx
                with sh.if_(sh.h >= 8):
                    sh.gu = sh.dy
                sh.gv = sh.dz
                with sh.if_(sh.h < 4):
                    sh.gv = sh.dy
                # Matches OSL's (h == 12) || (h == 14) on 4-bit h
                with sh.if_((sh.h & 13) == 12):
                    sh.gv = sh.dx
                with sh.if_((sh.h & 1) != 0):
                    sh.gu = -sh.gu
                with sh.if_((sh.h & 2) != 0):
                    sh.gv = -sh.gv

                sh.total += (sh.wx * sh.wyz) * (sh.gu + sh.gv)

    sh.result = sh.total * _PERLIN_SCALE_3D
    if signed:
        sh.return_(sh.result)
    else:
        sh.return_((sh.result + 1.0) * 0.5)


@export
def pnoise2d(
    sh,
    texcoord: 'Float2',
    period: 'Float2' = (4.0, 4.0),
) -> 'Float':
    """
    2D periodic Perlin noise in [0, 1], matching OSL's pnoise(x, y, px, py).

    Args:
        texcoord: 2D input coordinates
        period: 2D repetition period along each axis
    """
    if hasattr(sh, 'pnoise'):
        sh.return_(sh.pnoise(texcoord.x, texcoord.y, period.x, period.y))
        return

    _pnoise2d_impl(sh, texcoord, period, signed=False)


@export
def pnoise3d(
    sh,
    position: 'Float3',
    period: 'Float3' = (4.0, 4.0, 4.0),
) -> 'Float':
    """
    3D periodic Perlin noise in [0, 1], matching OSL's pnoise(P, Pperiod).

    Args:
        position: 3D input position
        period: 3D repetition period along each axis
    """
    if hasattr(sh, 'pnoise'):
        sh.return_(sh.pnoise(position, period))
        return

    _pnoise3d_impl(sh, position, period, signed=False)


@export
def psnoise2d(
    sh,
    texcoord: 'Float2',
    period: 'Float2' = (4.0, 4.0),
) -> 'Float':
    """
    2D signed periodic Perlin noise in [-1, 1], matching OSL's psnoise(x, y, px, py).

    Args:
        texcoord: 2D input coordinates
        period: 2D repetition period along each axis
    """
    if hasattr(sh, 'psnoise'):
        sh.return_(sh.psnoise(texcoord.x, texcoord.y, period.x, period.y))
        return

    _pnoise2d_impl(sh, texcoord, period, signed=True)


@export
def psnoise3d(
    sh,
    position: 'Float3',
    period: 'Float3' = (4.0, 4.0, 4.0),
) -> 'Float':
    """
    3D signed periodic Perlin noise in [-1, 1], matching OSL's psnoise(P, Pperiod).

    Args:
        position: 3D input position
        period: 3D repetition period along each axis
    """
    if hasattr(sh, 'psnoise'):
        sh.return_(sh.psnoise(position, period))
        return

    _pnoise3d_impl(sh, position, period, signed=True)
