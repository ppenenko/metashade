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
Spectral color utilities: blackbody radiation and monochromatic wavelength conversion.

References:
    Autodesk 3ds Max OSL Shaders (BlackBody.osl and Wavelength.osl by Zap Andersson)
    M. Krystek, "An algorithm to calculate correlated colour temperature",
        Color Research & Application, 10(1), 38-40, 1985.
    C. Wyman, P.-P. Sloan, and P. Shirley, "Simple Analytic Approximations to
        the CIE XYZ Color Matching Functions", JCGT, 2(2), 1-11, 2013.
"""

from metashade.modules import export


def _asymmetric_gaussian(sh, x, mean, scale_below, scale_above, var_name):
    """Emit a piecewise asymmetric Gaussian lobe exp(-0.5 * t^2)."""
    setattr(sh, var_name, (x - mean) * scale_above)
    with sh.if_(x < mean):
        setattr(sh, var_name, (x - mean) * scale_below)
    t = getattr(sh, var_name)
    return (-(t * t * 0.5)).exp()


@export
def blackbody(sh, temperature_k: 'Float') -> 'RgbF':
    """
    Approximate linear Rec.709 RGB color of a blackbody radiator.

    Uses Krystek's (1985) smooth analytic rational fit to the CIE 1960 UCS
    Planckian locus (1000 K to 40000 K), converts to CIE XYZ and linear
    Rec.709 / sRGB, clamps negative out-of-gamut components to zero, and
    normalizes by the maximum channel so the output lies in [0, 1].

    Args:
        temperature_k: Blackbody temperature in Kelvin (clamped to [1000, 40000])

    Returns:
        Normalized linear Rec.709 RGB chromaticity in [0, 1]
    """
    sh.t = temperature_k.clamp(1000.0, 40000.0) * 0.001
    sh.t2 = sh.t * sh.t

    # CIE 1960 UCS (u, v) chromaticity along the Planckian locus (Krystek 1985)
    sh.u = (
        sh.t2 * 0.128641212 + sh.t * 0.154118254 + 0.860117757
    ) / (
        sh.t2 * 0.708145163 + sh.t * 0.842420235 + 1.0
    )
    sh.v = (
        sh.t2 * 0.0420481691 + sh.t * 0.0422806245 + 0.317398726
    ) / (
        sh.t2 * 0.161456053 - sh.t * 0.0289741816 + 1.0
    )

    # Convert CIE 1960 (u, v) directly to CIE XYZ with Y = 1.0
    sh.x = sh.u * 1.5 / sh.v
    sh.z = (sh.Float(2.0) - sh.u * 0.5 - sh.v * 5.0) / sh.v

    # CIE XYZ -> linear Rec.709 / sRGB (D65)
    sh.r = (sh.x * 3.2404542 - 1.5371385 - sh.z * 0.4985314).max(0.0)
    sh.g = (sh.x * -0.9692660 + 1.8760108 + sh.z * 0.0415560).max(0.0)
    sh.b = (sh.x * 0.0556434 - 0.2040259 + sh.z * 1.0572252).max(0.0)

    sh.max_c = sh.r.max(sh.g).max(sh.b).max(1e-6)
    sh.return_(sh.RgbF((sh.r, sh.g, sh.b)) / sh.max_c)


@export
def wavelength_to_rgb(sh, wavelength_nm: 'Float') -> 'RgbF':
    """
    Convert a monochromatic light wavelength (380-780 nm) to linear Rec.709 RGB.

    Evaluates the Wyman, Sloan & Shirley (2013) piecewise Gaussian analytic
    approximation to the CIE 1931 2-degree XYZ color matching functions,
    transforms to linear Rec.709 / sRGB (D65), and clamps negative
    out-of-gamut channels to zero. Returns black outside [380, 780] nm.

    Args:
        wavelength_nm: Wavelength in nanometers (visible range 380-780 nm)

    Returns:
        Non-negative linear Rec.709 RGB tristimulus color
    """
    with sh.if_(wavelength_nm < 380.0):
        sh.return_(sh.RgbF(0.0))
    with sh.if_(wavelength_nm > 780.0):
        sh.return_(sh.RgbF(0.0))

    # Piecewise Gaussian CIE 1931 color matching functions (Wyman et al. 2013)
    gx1 = _asymmetric_gaussian(sh, wavelength_nm, 442.0, 0.0624, 0.0374, 'tx1')
    gx2 = _asymmetric_gaussian(sh, wavelength_nm, 599.8, 0.0264, 0.0323, 'tx2')
    gx3 = _asymmetric_gaussian(sh, wavelength_nm, 501.1, 0.0490, 0.0382, 'tx3')
    sh.x = gx1 * 0.362 + gx2 * 1.056 - gx3 * 0.065

    gy1 = _asymmetric_gaussian(sh, wavelength_nm, 568.8, 0.0213, 0.0247, 'ty1')
    gy2 = _asymmetric_gaussian(sh, wavelength_nm, 530.9, 0.0613, 0.0322, 'ty2')
    sh.y = gy1 * 0.821 + gy2 * 0.286

    gz1 = _asymmetric_gaussian(sh, wavelength_nm, 437.0, 0.0845, 0.0278, 'tz1')
    gz2 = _asymmetric_gaussian(sh, wavelength_nm, 459.0, 0.0385, 0.0725, 'tz2')
    sh.z = gz1 * 1.217 + gz2 * 0.681

    # CIE XYZ -> linear Rec.709 / sRGB (D65)
    sh.r = (sh.x * 3.2404542 - sh.y * 1.5371385 - sh.z * 0.4985314).max(0.0)
    sh.g = (sh.x * -0.9692660 + sh.y * 1.8760108 + sh.z * 0.0415560).max(0.0)
    sh.b = (sh.x * 0.0556434 - sh.y * 0.2040259 + sh.z * 1.0572252).max(0.0)

    sh.return_(sh.RgbF((sh.r, sh.g, sh.b)))
