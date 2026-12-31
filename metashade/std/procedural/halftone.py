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
Procedural halftone dot-grid patterns.

References:
    Inspired by Halftone.osl by Zap Andersson from the Autodesk 3ds Max OSL
    Shaders library (Copyright 2019 Autodesk Inc., Apache-2.0):
    https://github.com/ADN-DevTech/3dsMax-OSL-Shaders
"""

from metashade.modules import export


@export
def halftone2d(
    sh,
    texcoord: 'Float2',
    frequency: 'Float' = 8.0,
    angle: 'Float' = 45.0,
    dot_radius: 'Float' = 0.25,
    softness: 'Float' = 0.05,
    dot_color: 'RgbF' = (0.0, 0.0, 0.0),
    background_color: 'RgbF' = (1.0, 1.0, 1.0),
) -> 'RgbF':
    """
    2D procedural halftone dot-grid pattern with rotation and soft edges.

    Args:
        texcoord: 2D texture coordinates
        frequency: Number of halftone cells per unit of texcoord
        angle: Rotation angle of the dot grid in degrees
        dot_radius: Dot radius in cell units (0.5 fills the cell width)
        softness: Width of the smooth transition around the dot boundary
        dot_color: Foreground color of the dots
        background_color: Background color between the dots
    """
    sh.rad = angle.radians()
    sh.cos_a = sh.rad.cos()
    sh.sin_a = sh.rad.sin()

    sh.gx = (texcoord.x * sh.cos_a - texcoord.y * sh.sin_a) * frequency
    sh.gy = (texcoord.x * sh.sin_a + texcoord.y * sh.cos_a) * frequency

    sh.dx = (sh.gx - sh.gx.floor()) - 0.5
    sh.dy = (sh.gy - sh.gy.floor()) - 0.5
    sh.dist = (sh.dx * sh.dx + sh.dy * sh.dy).sqrt()

    sh.half_soft = (softness * 0.5).clamp(0.00001, 0.5)
    sh.factor = sh.dist.smoothstep(
        dot_radius - sh.half_soft,
        dot_radius + sh.half_soft,
    )
    sh.return_(sh.factor.lerp(dot_color, background_color))
