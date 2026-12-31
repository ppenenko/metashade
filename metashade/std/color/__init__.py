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
Color space conversions, color grading, and spectral utilities.

Ported from Autodesk 3ds Max Shipping OSL Shaders (by Zap Andersson) and
standard OSL color math into pure cross-target Metashade functions.

Submodules:
    spaces: Luminance and RGB/HSV/HSL color space conversions
    grading: Lift/Gamma/Gain and Tri-Tone color grading
    spectral: Blackbody radiation and spectral wavelength conversion
"""

from . import spaces
from . import grading
from . import spectral
