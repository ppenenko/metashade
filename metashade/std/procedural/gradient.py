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
Procedural color gradients.

References:
    Inspired by FourPointGradient.osl by Zap Andersson from the Autodesk 3ds
    Max OSL Shaders library (Copyright 2019 Autodesk Inc., Apache-2.0):
    https://github.com/ADN-DevTech/3dsMax-OSL-Shaders
"""

from metashade.modules import export


@export
def four_point_gradient2d(
    sh,
    texcoord: 'Float2',
    top_left: 'RgbF' = (1.0, 0.4, 0.4),
    top_right: 'RgbF' = (0.2, 1.0, 0.6),
    bottom_left: 'RgbF' = (0.2, 0.5, 0.9),
    bottom_right: 'RgbF' = (0.7, 0.5, 0.6),
    u_center: 'Float' = 0.5,
    v_center: 'Float' = 0.5,
) -> 'RgbF':
    """
    Bilinear 4-corner color gradient with adjustable midpoint bias.

    Args:
        texcoord: 2D texture coordinates in [0, 1]
        top_left: Color at the top-left corner (0, 1)
        top_right: Color at the top-right corner (1, 1)
        bottom_left: Color at the bottom-left corner (0, 0)
        bottom_right: Color at the bottom-right corner (1, 0)
        u_center: Horizontal midpoint bias in [0, 1] (0.5 is linear)
        v_center: Vertical midpoint bias in [0, 1] (0.5 is linear)
    """
    sh.tx = texcoord.x.saturate().pow(sh.Float(50.0).pow(u_center - 0.5))
    sh.ty = texcoord.y.saturate().pow(sh.Float(50.0).pow(v_center - 0.5))

    sh.left = sh.ty.lerp(bottom_left, top_left)
    sh.right = sh.ty.lerp(bottom_right, top_right)
    sh.return_(sh.tx.lerp(sh.left, sh.right))
