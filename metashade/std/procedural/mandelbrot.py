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
Mandelbrot set fractals.

References:
    https://en.wikipedia.org/wiki/Mandelbrot_set
    Inspired by Mandelbrot.osl by Zap Andersson from the Autodesk 3ds Max OSL
    Shaders library (Copyright 2019 Autodesk Inc., Apache-2.0):
    https://github.com/ADN-DevTech/3dsMax-OSL-Shaders
"""

from metashade.modules import export


@export
def mandelbrot2d(
    sh,
    texcoord: 'Float2',
    center_x: 'Float' = -0.5,
    center_y: 'Float' = 0.0,
    scale: 'Float' = 3.0,
    max_iterations: 'Int' = 64,
    phase: 'Float' = 0.0,
) -> 'RgbF':
    """
    Color of the Mandelbrot set of z^2 + c, centered on texcoord 0.5.

    Points in the set are black, and escaping points cycle through a
    trigonometric palette with the number of iterations before they escape.

    Args:
        texcoord: Point in the complex plane, before scaling
        center_x: Real coordinate at texcoord 0.5
        center_y: Imaginary coordinate at texcoord 0.5
        scale: Extent of the complex plane per unit of texcoord
        max_iterations: Maximum number of iterations of z^2 + c
        phase: Offset of the color palette
    """
    sh.cx = (texcoord.x - 0.5) * scale + center_x
    sh.cy = (texcoord.y - 0.5) * scale + center_y
    sh.zx = sh.Float(0.0)
    sh.zy = sh.Float(0.0)
    sh.count = sh.Float(0.0)

    # Escaped points stop updating rather than breaking out of the loop.
    with sh.for_(i=max_iterations):
        with sh.if_(sh.zx * sh.zx + sh.zy * sh.zy < 4.0):
            sh.next_zx = sh.zx * sh.zx - sh.zy * sh.zy + sh.cx
            sh.zy = sh.zx * sh.zy * 2.0 + sh.cy
            sh.zx = sh.next_zx
            sh.count += 1.0

    with sh.if_(sh.zx * sh.zx + sh.zy * sh.zy < 4.0):
        sh.return_(sh.RgbF(0.0))

    sh.hue = sh.count * 0.23 + phase
    sh.return_(sh.RgbF((
        sh.hue.sin() * 0.5 + 0.5,
        (sh.hue + 2.09439).sin() * 0.5 + 0.5,
        (sh.hue + 4.18879).sin() * 0.5 + 0.5,
    )))
