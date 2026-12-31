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
Color space conversions and luminance utilities.

References:
    Autodesk 3ds Max OSL Shaders (ColorSpace.osl by Changsoo Eun / Zap Andersson)
    Open Shading Language Specification (transformc / luminance)
    ITU-R BT.709 / IEC 61966-2-1 (Rec.709 / sRGB luminance weights)
"""

from metashade.modules import export


@export
def luminance(sh, rgb: 'RgbF') -> 'Float':
    """
    Compute linear Rec.709 / sRGB relative luminance of an RGB color.

    Args:
        rgb: Linear Rec.709 RGB color

    Returns:
        Relative luminance Y = 0.2126*R + 0.7152*G + 0.0722*B
    """
    sh.return_(rgb.r * 0.2126 + rgb.g * 0.7152 + rgb.b * 0.0722)


@export
def rgb_to_hsv(sh, rgb: 'RgbF') -> 'Float3':
    """
    Convert an RGB color to HSV (hue, saturation, value).

    Args:
        rgb: Input RGB color

    Returns:
        Float3(h, s, v) with hue h in [0, 1), saturation s in [0, 1],
        and value v = max(r, g, b)
    """
    sh.cmax = rgb.r.max(rgb.g).max(rgb.b)
    sh.cmin = rgb.r.min(rgb.g).min(rgb.b)
    sh.delta = sh.cmax - sh.cmin

    sh.h = sh.Float(0.0)
    sh.s = sh.Float(0.0)
    with sh.if_(sh.cmax > 0.0):
        sh.s = sh.delta / sh.cmax

    with sh.if_(sh.delta > 0.0):
        with sh.if_(sh.cmax == rgb.r):
            sh.h = (rgb.g - rgb.b) / sh.delta
        with sh.else_():
            with sh.if_(sh.cmax == rgb.g):
                sh.h = (rgb.b - rgb.r) / sh.delta + 2.0
            with sh.else_():
                sh.h = (rgb.r - rgb.g) / sh.delta + 4.0
        sh.h = sh.h / 6.0
        sh.h = sh.h - sh.h.floor()

    sh.return_(sh.Float3((sh.h, sh.s, sh.cmax)))


@export
def hsv_to_rgb(sh, hsv: 'Float3') -> 'RgbF':
    """
    Convert an HSV triple (hue, saturation, value) to an RGB color.

    Args:
        hsv: Float3(h, s, v) with hue h wrapped modulo 1

    Returns:
        Converted RGB color
    """
    sh.h6 = (hsv.x - hsv.x.floor()) * 6.0
    sh.hue_rgb = sh.RgbF((
        ((sh.h6 - 3.0).abs() - 1.0).saturate(),
        (sh.Float(2.0) - (sh.h6 - 2.0).abs()).saturate(),
        (sh.Float(2.0) - (sh.h6 - 4.0).abs()).saturate(),
    ))
    sh.return_(hsv.y.lerp(sh.RgbF(1.0), sh.hue_rgb) * hsv.z)


@export
def rgb_to_hsl(sh, rgb: 'RgbF') -> 'Float3':
    """
    Convert an RGB color to HSL (hue, saturation, lightness).

    Args:
        rgb: Input RGB color

    Returns:
        Float3(h, s, l) with hue h in [0, 1), saturation s in [0, 1],
        and lightness l = 0.5 * (max(r, g, b) + min(r, g, b))
    """
    sh.cmax = rgb.r.max(rgb.g).max(rgb.b)
    sh.cmin = rgb.r.min(rgb.g).min(rgb.b)
    sh.delta = sh.cmax - sh.cmin
    sh.l = (sh.cmax + sh.cmin) * 0.5

    sh.h = sh.Float(0.0)
    sh.s = sh.Float(0.0)
    with sh.if_(sh.delta > 0.0):
        sh.denom = sh.Float(1.0) - (sh.l * 2.0 - 1.0).abs()
        with sh.if_(sh.denom > 0.0):
            sh.s = sh.delta / sh.denom

        with sh.if_(sh.cmax == rgb.r):
            sh.h = (rgb.g - rgb.b) / sh.delta
        with sh.else_():
            with sh.if_(sh.cmax == rgb.g):
                sh.h = (rgb.b - rgb.r) / sh.delta + 2.0
            with sh.else_():
                sh.h = (rgb.r - rgb.g) / sh.delta + 4.0
        sh.h = sh.h / 6.0
        sh.h = sh.h - sh.h.floor()

    sh.return_(sh.Float3((sh.h, sh.s, sh.l)))


@export
def hsl_to_rgb(sh, hsl: 'Float3') -> 'RgbF':
    """
    Convert an HSL triple (hue, saturation, lightness) to an RGB color.

    Args:
        hsl: Float3(h, s, l) with hue h wrapped modulo 1

    Returns:
        Converted RGB color
    """
    sh.h6 = (hsl.x - hsl.x.floor()) * 6.0
    sh.hue_rgb = sh.RgbF((
        ((sh.h6 - 3.0).abs() - 1.0).saturate(),
        (sh.Float(2.0) - (sh.h6 - 2.0).abs()).saturate(),
        (sh.Float(2.0) - (sh.h6 - 4.0).abs()).saturate(),
    ))
    sh.chroma = (sh.Float(1.0) - (hsl.z * 2.0 - 1.0).abs()) * hsl.y
    sh.l = hsl.z
    sh.return_((sh.hue_rgb - sh.RgbF(0.5)) * sh.chroma + sh.RgbF(sh.l))
