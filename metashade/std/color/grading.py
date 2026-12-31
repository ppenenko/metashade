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
Color grading modifiers ported from Autodesk 3ds Max Shipping OSL Shaders.

References:
    LiftGammaGain.osl by Zap Andersson (Autodesk 3dsMax-OSL-Shaders, Apache-2.0)
    TriTone.osl by Zap Andersson (Autodesk 3dsMax-OSL-Shaders, Apache-2.0)
"""

from metashade.modules import export


@export
def lift_gamma_gain(
    sh,
    rgb: 'RgbF',
    lift: 'Float' = 0.0,
    gamma: 'Float' = 1.0,
    gain: 'Float' = 1.0,
) -> 'RgbF':
    """
    Apply a Lift / Gamma / Gain color modifier: lift + pow(max(rgb, 0), gamma) * gain.

    Faithful to Autodesk 3ds Max LiftGammaGain.osl by Zap Andersson.
    Negative input channels are clamped to 0.0 before pow() for well-defined
    behavior across HLSL, GLSL, and OSL.

    Args:
        rgb: Input color
        lift: Additive shadow offset (black level)
        gamma: Power exponent applied to input channels
        gain: Multiplicative highlight scale (white level)

    Returns:
        Graded RGB color
    """
    sh.return_(
        sh.RgbF(lift) + rgb.max(sh.RgbF(0.0)).pow(sh.RgbF(gamma)) * gain
    )


@export
def tri_tone(
    sh,
    rgb: 'RgbF',
    shadows: 'RgbF' = (0.0, 0.0, 0.0),
    midtones: 'RgbF' = (0.3, 0.12, 0.06),
    highlights: 'RgbF' = (1.0, 1.0, 1.0),
    midtone_lum: 'Float' = 0.2,
) -> 'RgbF':
    """
    Remap an input color across Shadows, Midtones, and Highlights.

    Faithful to Autodesk 3ds Max TriTone.osl by Zap Andersson. Each channel
    interpolates linearly from shadows to midtones on [0, midtone_lum] and
    from midtones to highlights on [midtone_lum, 1].

    Args:
        rgb: Input color
        shadows: Output color for input values at or below 0.0
        midtones: Output color at midtone_lum
        highlights: Output color for input values at or above 1.0
        midtone_lum: Pivot value in (0, 1) where midtones apply

    Returns:
        Tri-tone graded RGB color
    """
    sh.mid = midtone_lum.clamp(1e-6, 1.0 - 1e-6)
    sh.below = (rgb / sh.mid).saturate()
    sh.above = ((rgb - sh.RgbF(sh.mid)) / (sh.Float(1.0) - sh.mid)).saturate()
    sh.return_(
        sh.below.lerp(shadows, sh.above.lerp(midtones, highlights))
    )
