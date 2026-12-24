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
Simplex and unsigned simplex noise matching Open Shading Language's
``noise("simplex", ...)`` and ``noise("usimplex", ...)``.

On OSL targets, delegates directly to OSL's built-in ``noise(...)``.
On GLSL and HLSL targets, emits a faithful port of OSL's ``simplexnoise2``
and ``simplexnoise3`` implementations (``src/liboslnoise/simplexnoise.cpp``,
``src/include/OSL/oslnoise.h``) using Bob Jenkins ``bjfinal`` hashing.
"""

from metashade.modules import export
from metashade.std.procedural import _bjhash

# OSL scramble() XOR constant (src/liboslnoise/simplexnoise.cpp).
_SCRAMBLE_MAGIC = 0xdeadbeef

# Skewing/unskewing factors matching OSL's simplexnoise2 / simplexnoise3.
_F2 = 0.366025403  # 0.5 * (sqrt(3.0) - 1.0)
_G2 = 0.211324865  # (3.0 - sqrt(3.0)) / 6.0
_F3 = 0.333333333  # 1 / 3
_G3 = 0.166666667  # 1 / 6

# Empirical scale factors matching OSL's simplexnoise2 / simplexnoise3.
_SCALE2 = 64.0
_SCALE3 = 68.0

# Exact gradient lookup tables from OSL src/liboslnoise/simplexnoise.cpp.
_GRAD2_LUT = (
    (-1, -1), ( 1,  0), (-1,  0), ( 1,  1),
    (-1,  1), ( 0, -1), ( 0,  1), ( 1, -1),
)

_GRAD3_LUT = (
    ( 1,  0,  1), ( 0,  1,  1), (-1,  0,  1), ( 0, -1,  1),
    ( 1,  0, -1), ( 0,  1, -1), (-1,  0, -1), ( 0, -1, -1),
    ( 1, -1,  0), ( 1,  1,  0), (-1,  1,  0), (-1, -1,  0),
    ( 1,  0,  1), (-1,  0,  1), ( 0,  1, -1), ( 0, -1, -1),
)


def _pack_grad_axis(lut, axis: int) -> int:
    """Pack a {-1, 0, 1} gradient axis (up to 16 entries) into a uint32.

    Each entry occupies 2 bits encoding ``value + 1`` in ``{0, 1, 2}``.
    """
    packed = 0
    for idx, vec in enumerate(lut):
        packed |= (vec[axis] + 1) << (idx * 2)
    return packed


_GRAD2_X = _pack_grad_axis(_GRAD2_LUT, 0)
_GRAD2_Y = _pack_grad_axis(_GRAD2_LUT, 1)

_GRAD3_X = _pack_grad_axis(_GRAD3_LUT, 0)
_GRAD3_Y = _pack_grad_axis(_GRAD3_LUT, 1)
_GRAD3_Z = _pack_grad_axis(_GRAD3_LUT, 2)


def _accum_corner2d(sh, accum, ci, cj, dx, dy, t_val) -> None:
    with sh.if_(t_val >= 0.0):
        sh.a = ci.bit_cast(sh.UInt)
        sh.b = cj.bit_cast(sh.UInt)
        sh.c = sh.UInt(_SCRAMBLE_MAGIC)
        _bjhash.bjfinal(sh.a, sh.b, sh.c)
        sh.shift = (sh.c & 7) << 1
        sh.gx = ((sh.UInt(_GRAD2_X) >> sh.shift) & 3).static_cast(sh.Float) - 1.0
        sh.gy = ((sh.UInt(_GRAD2_Y) >> sh.shift) & 3).static_cast(sh.Float) - 1.0
        sh.tsq = t_val * t_val
        accum += (sh.tsq * sh.tsq) * (sh.gx * dx + sh.gy * dy)


def _accum_corner3d(sh, accum, ci, cj, ck, dx, dy, dz, t_val) -> None:
    with sh.if_(t_val >= 0.0):
        # Inner scramble(k, seed=0): bjfinal(uint(k), 0u, 0xdeadbeefu)
        sh.a = ck.bit_cast(sh.UInt)
        sh.b = sh.UInt(0)
        sh.c = sh.UInt(_SCRAMBLE_MAGIC)
        _bjhash.bjfinal(sh.a, sh.b, sh.c)
        # Outer scramble(i, j, inner): bjfinal(uint(i), uint(j), inner ^ 0xdeadbeefu)
        sh.a = ci.bit_cast(sh.UInt)
        sh.b = cj.bit_cast(sh.UInt)
        sh.c ^= _SCRAMBLE_MAGIC
        _bjhash.bjfinal(sh.a, sh.b, sh.c)
        sh.shift = (sh.c & 15) << 1
        sh.gx = ((sh.UInt(_GRAD3_X) >> sh.shift) & 3).static_cast(sh.Float) - 1.0
        sh.gy = ((sh.UInt(_GRAD3_Y) >> sh.shift) & 3).static_cast(sh.Float) - 1.0
        sh.gz = ((sh.UInt(_GRAD3_Z) >> sh.shift) & 3).static_cast(sh.Float) - 1.0
        sh.tsq = t_val * t_val
        accum += (sh.tsq * sh.tsq) * (sh.gx * dx + sh.gy * dy + sh.gz * dz)


def _emit_simplex2d(sh, texcoord):
    sh.s = (texcoord.x + texcoord.y) * _F2
    sh.i = (texcoord.x + sh.s).floor().static_cast(sh.Int)
    sh.j = (texcoord.y + sh.s).floor().static_cast(sh.Int)

    sh.t = (sh.i + sh.j).static_cast(sh.Float) * _G2
    sh.x0 = texcoord.x - (sh.i.static_cast(sh.Float) - sh.t)
    sh.y0 = texcoord.y - (sh.j.static_cast(sh.Float) - sh.t)

    sh.i1 = sh.Int(0)
    sh.j1 = sh.Int(1)
    with sh.if_(sh.x0 > sh.y0):
        sh.i1 = 1
        sh.j1 = 0

    sh.x1 = sh.x0 - sh.i1.static_cast(sh.Float) + _G2
    sh.y1 = sh.y0 - sh.j1.static_cast(sh.Float) + _G2
    sh.x2 = sh.x0 - 1.0 + 2.0 * _G2
    sh.y2 = sh.y0 - 1.0 + 2.0 * _G2

    sh.n = sh.Float(0.0)

    sh.t0 = sh.Float(0.5) - sh.x0 * sh.x0 - sh.y0 * sh.y0
    _accum_corner2d(sh, sh.n, sh.i, sh.j, sh.x0, sh.y0, sh.t0)

    sh.t1 = sh.Float(0.5) - sh.x1 * sh.x1 - sh.y1 * sh.y1
    _accum_corner2d(sh, sh.n, sh.i + sh.i1, sh.j + sh.j1, sh.x1, sh.y1, sh.t1)

    sh.t2 = sh.Float(0.5) - sh.x2 * sh.x2 - sh.y2 * sh.y2
    _accum_corner2d(sh, sh.n, sh.i + 1, sh.j + 1, sh.x2, sh.y2, sh.t2)

    return sh.n * _SCALE2


def _emit_simplex3d(sh, position):
    sh.s = (position.x + position.y + position.z) * _F3
    sh.i = (position.x + sh.s).floor().static_cast(sh.Int)
    sh.j = (position.y + sh.s).floor().static_cast(sh.Int)
    sh.k = (position.z + sh.s).floor().static_cast(sh.Int)

    sh.t = (sh.i + sh.j + sh.k).static_cast(sh.Float) * _G3
    sh.x0 = position.x - (sh.i.static_cast(sh.Float) - sh.t)
    sh.y0 = position.y - (sh.j.static_cast(sh.Float) - sh.t)
    sh.z0 = position.z - (sh.k.static_cast(sh.Float) - sh.t)

    sh.i1 = sh.Int(0)
    sh.j1 = sh.Int(0)
    sh.k1 = sh.Int(0)
    sh.i2 = sh.Int(0)
    sh.j2 = sh.Int(0)
    sh.k2 = sh.Int(0)
    with sh.if_(sh.x0 >= sh.y0):
        with sh.if_(sh.y0 >= sh.z0):
            sh.i1 = 1
            sh.i2 = 1
            sh.j2 = 1
        with sh.else_():
            with sh.if_(sh.x0 >= sh.z0):
                sh.i1 = 1
                sh.i2 = 1
                sh.k2 = 1
            with sh.else_():
                sh.k1 = 1
                sh.i2 = 1
                sh.k2 = 1
    with sh.else_():
        with sh.if_(sh.y0 < sh.z0):
            sh.k1 = 1
            sh.j2 = 1
            sh.k2 = 1
        with sh.else_():
            with sh.if_(sh.x0 < sh.z0):
                sh.j1 = 1
                sh.j2 = 1
                sh.k2 = 1
            with sh.else_():
                sh.j1 = 1
                sh.i2 = 1
                sh.j2 = 1

    sh.x1 = sh.x0 - sh.i1.static_cast(sh.Float) + _G3
    sh.y1 = sh.y0 - sh.j1.static_cast(sh.Float) + _G3
    sh.z1 = sh.z0 - sh.k1.static_cast(sh.Float) + _G3
    sh.x2 = sh.x0 - sh.i2.static_cast(sh.Float) + 2.0 * _G3
    sh.y2 = sh.y0 - sh.j2.static_cast(sh.Float) + 2.0 * _G3
    sh.z2 = sh.z0 - sh.k2.static_cast(sh.Float) + 2.0 * _G3
    sh.x3 = sh.x0 - 1.0 + 3.0 * _G3
    sh.y3 = sh.y0 - 1.0 + 3.0 * _G3
    sh.z3 = sh.z0 - 1.0 + 3.0 * _G3

    sh.n = sh.Float(0.0)

    sh.t0 = sh.Float(0.5) - sh.x0 * sh.x0 - sh.y0 * sh.y0 - sh.z0 * sh.z0
    _accum_corner3d(sh, sh.n, sh.i, sh.j, sh.k, sh.x0, sh.y0, sh.z0, sh.t0)

    sh.t1 = sh.Float(0.5) - sh.x1 * sh.x1 - sh.y1 * sh.y1 - sh.z1 * sh.z1
    _accum_corner3d(
        sh, sh.n, sh.i + sh.i1, sh.j + sh.j1, sh.k + sh.k1,
        sh.x1, sh.y1, sh.z1, sh.t1
    )

    sh.t2 = sh.Float(0.5) - sh.x2 * sh.x2 - sh.y2 * sh.y2 - sh.z2 * sh.z2
    _accum_corner3d(
        sh, sh.n, sh.i + sh.i2, sh.j + sh.j2, sh.k + sh.k2,
        sh.x2, sh.y2, sh.z2, sh.t2
    )

    sh.t3 = sh.Float(0.5) - sh.x3 * sh.x3 - sh.y3 * sh.y3 - sh.z3 * sh.z3
    _accum_corner3d(
        sh, sh.n, sh.i + 1, sh.j + 1, sh.k + 1,
        sh.x3, sh.y3, sh.z3, sh.t3
    )

    return sh.n * _SCALE3


@export
def simplex2d(
    sh,
    texcoord: 'Float2',
) -> 'Float':
    """
    2D simplex noise in [-1, 1], matching OSL's noise("simplex", x, y).

    Args:
        texcoord: 2D input coordinates
    """
    if hasattr(sh, 'noise'):
        sh.return_(sh.noise('simplex', texcoord.x, texcoord.y))
        return

    sh.return_(_emit_simplex2d(sh, texcoord))


@export
def simplex3d(
    sh,
    position: 'Float3',
) -> 'Float':
    """
    3D simplex noise in [-1, 1], matching OSL's noise("simplex", point).

    Args:
        position: 3D input position
    """
    if hasattr(sh, 'noise'):
        sh.return_(sh.noise('simplex', position))
        return

    sh.return_(_emit_simplex3d(sh, position))


@export
def usimplex2d(
    sh,
    texcoord: 'Float2',
) -> 'Float':
    """
    2D unsigned simplex noise in [0, 1], matching OSL's noise("usimplex", x, y).

    Args:
        texcoord: 2D input coordinates
    """
    if hasattr(sh, 'noise'):
        sh.return_(sh.noise('usimplex', texcoord.x, texcoord.y))
        return

    sh.return_((_emit_simplex2d(sh, texcoord) + 1.0) * 0.5)


@export
def usimplex3d(
    sh,
    position: 'Float3',
) -> 'Float':
    """
    3D unsigned simplex noise in [0, 1], matching OSL's noise("usimplex", point).

    Args:
        position: 3D input position
    """
    if hasattr(sh, 'noise'):
        sh.return_(sh.noise('usimplex', position))
        return

    sh.return_((_emit_simplex3d(sh, position) + 1.0) * 0.5)
