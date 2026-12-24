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
Uncorrelated hash noise matching Open Shading Language's ``hashnoise``.

On OSL targets, delegates directly to OSL's built-in ``hashnoise(...)``.
On GLSL and HLSL targets, emits a bit-exact port of OSL's ``HashNoise``
implementation (``src/include/OSL/oslnoise.h``) using Bob Jenkins ``bjfinal``.
"""

from metashade.modules import export
from metashade.std.procedural import _bjhash


@export
def hashnoise2d(
    sh,
    texcoord: 'Float2',
) -> 'Float':
    """
    2D uncorrelated hash noise in [0, 1], matching OSL's hashnoise(x, y).

    Args:
        texcoord: 2D input coordinates
    """
    if hasattr(sh, 'hashnoise'):
        sh.return_(sh.hashnoise(texcoord.x, texcoord.y))
        return

    seed = _bjhash.inthash_seed(2)
    sh.a = sh.UInt(seed) + texcoord.x.bit_cast(sh.UInt)
    sh.b = sh.UInt(seed) + texcoord.y.bit_cast(sh.UInt)
    sh.c = sh.UInt(seed)
    _bjhash.bjfinal(sh.a, sh.b, sh.c)
    sh.return_(_bjhash.bits_to_01(sh, sh.c))


@export
def hashnoise3d(
    sh,
    position: 'Float3',
) -> 'Float':
    """
    3D uncorrelated hash noise in [0, 1], matching OSL's hashnoise(point).

    Args:
        position: 3D input position
    """
    if hasattr(sh, 'hashnoise'):
        sh.return_(sh.hashnoise(position))
        return

    seed = _bjhash.inthash_seed(3)
    sh.a = sh.UInt(seed) + position.x.bit_cast(sh.UInt)
    sh.b = sh.UInt(seed) + position.y.bit_cast(sh.UInt)
    sh.c = sh.UInt(seed) + position.z.bit_cast(sh.UInt)
    _bjhash.bjfinal(sh.a, sh.b, sh.c)
    sh.return_(_bjhash.bits_to_01(sh, sh.c))
