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
Procedural checkerboard patterns.

References:
    Inspired by Checker.osl by Zap Andersson from the Autodesk 3ds Max OSL
    Shaders library (Copyright 2019 Autodesk Inc., Apache-2.0):
    https://github.com/ADN-DevTech/3dsMax-OSL-Shaders
"""

from metashade.modules import export


@export
def checker2d(
    sh,
    texcoord: 'Float2',
    scale: 'Float' = 0.25,
    color1: 'RgbF' = (1.0, 1.0, 0.2),
    color2: 'RgbF' = (0.2, 0.2, 1.0),
) -> 'RgbF':
    """
    2D procedural checkerboard pattern alternating between two colors.

    Args:
        texcoord: 2D texture coordinates
        scale: Size of each checker square in texcoord units
        color1: Color of even checker squares
        color2: Color of odd checker squares
    """
    sh.cell_sum = (texcoord.x / scale).floor() + (texcoord.y / scale).floor()
    sh.parity = sh.cell_sum - (sh.cell_sum * 0.5).floor() * 2.0

    with sh.if_(sh.parity < 0.5):
        sh.return_(color1)

    sh.return_(color2)
