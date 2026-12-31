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
Scalar procedural shaping, easing, remapping, pulse, and waveform primitives.

References:
    - Open Shading Language (OSL) ``stdosl.h`` (``linearstep``)
    - Ken Perlin, "Improving Noise", SIGGRAPH 2002 (quintic fade curve)
    - Christophe Schlick, "Fast Alternatives to Perlin's Bias and Gain
      Functions", Graphics Gems IV, 1994, pp. 401-403
    - David S. Ebert et al., "Texturing & Modeling: A Procedural Approach"
"""

from metashade.modules import export


@export
def linear_step(
    sh,
    edge0: 'Float',
    edge1: 'Float',
    x: 'Float',
) -> 'Float':
    """Linear ramp from 0 to 1 between edge0 and edge1, clamped to [0, 1].

    Matches OSL ``stdosl.h`` ``linearstep`` semantics (named ``linear_step``
    to avoid redefining OSL's built-in ``linearstep``): handles both
    ``edge0 < edge1`` and inverted ``edge0 > edge1``, and falls back to
    ``step(edge0, x)`` when ``edge0 == edge1``.

    Args:
        edge0: Lower (or starting) edge value where output reaches 0
        edge1: Upper (or ending) edge value where output reaches 1
        x: Input value

    Returns:
        Clamped linear interpolation parameter in ``[0, 1]``
    """
    with sh.if_(edge0 != edge1):
        sh.return_(((x - edge0) / (edge1 - edge0)).saturate())
    sh.return_(edge0.step(x))


@export
def smoothstep_quintic(
    sh,
    edge0: 'Float',
    edge1: 'Float',
    x: 'Float',
) -> 'Float':
    """C2-continuous quintic Hermite interpolation between edge0 and edge1.

    Uses Ken Perlin's improved fade polynomial ``6*t^5 - 15*t^4 + 10*t^3``
    (evaluated in Horner form ``t^3 * (t * (6*t - 15) + 10)``), whose first
    and second derivatives vanish at both endpoints. Falls back to
    ``step(edge0, x)`` when ``edge0 == edge1``.

    Args:
        edge0: Lower (or starting) edge value where output reaches 0
        edge1: Upper (or ending) edge value where output reaches 1
        x: Input value

    Returns:
        Quintic-smoothed value in ``[0, 1]``
    """
    with sh.if_(edge0 == edge1):
        sh.return_(edge0.step(x))
    sh.t = ((x - edge0) / (edge1 - edge0)).saturate()
    sh.return_(
        sh.t * sh.t * sh.t * (sh.t * (sh.t * 6.0 - 15.0) + 10.0)
    )


@export
def remap(
    sh,
    x: 'Float',
    in_min: 'Float',
    in_max: 'Float',
    out_min: 'Float',
    out_max: 'Float',
) -> 'Float':
    """Clamped linear remap from [in_min, in_max] to [out_min, out_max].

    Matches Houdini VEX ``fit`` and 3ds Max ``FloatRange.osl`` (clamped mode):
    clamps the normalized input parameter to ``[0, 1]`` before interpolating
    between ``out_min`` and ``out_max``. When ``in_min == in_max``, returns
    ``out_min`` for ``x < in_min`` and ``out_max`` for ``x >= in_min``.

    Args:
        x: Input value
        in_min: Start of input range
        in_max: End of input range
        out_min: Start of output range
        out_max: End of output range

    Returns:
        Remapped value clamped to the interval between ``out_min`` and
        ``out_max``
    """
    with sh.if_(in_min == in_max):
        sh.return_(in_min.step(x).lerp(out_min, out_max))
    sh.t = ((x - in_min) / (in_max - in_min)).saturate()
    sh.return_(sh.t.lerp(out_min, out_max))


@export
def remap_unclamped(
    sh,
    x: 'Float',
    in_min: 'Float',
    in_max: 'Float',
    out_min: 'Float',
    out_max: 'Float',
) -> 'Float':
    """Unclamped linear remap from [in_min, in_max] to [out_min, out_max].

    Extrapolates linearly outside ``[in_min, in_max]`` (like Houdini VEX
    ``efit`` and MaterialX ``remap``). Returns ``out_min`` when
    ``in_min == in_max``.

    Args:
        x: Input value
        in_min: Start of input range
        in_max: End of input range
        out_min: Start of output range
        out_max: End of output range

    Returns:
        Linearly remapped (and possibly extrapolated) value
    """
    with sh.if_(in_min == in_max):
        sh.return_(out_min)
    sh.t = (x - in_min) / (in_max - in_min)
    sh.return_(sh.t.lerp(out_min, out_max))


@export
def bias(sh, x: 'Float', b: 'Float') -> 'Float':
    """Schlick's fast rational bias shaping function on [0, 1].

    Maps ``x`` in ``[0, 1]`` through a smooth monotonic curve passing through
    ``(0, 0)``, ``(0.5, b)``, and ``(1, 1)`` using Christophe Schlick's
    rational approximation (Graphics Gems IV):

        bias(x, b) = (b * x) / ((1 - b) * (1 - x) + b * x)

    which is algebraically equivalent to ``x / ((1/b - 2) * (1 - x) + 1)``
    while avoiding division by ``b``. ``b = 0.5`` is the identity, ``b > 0.5``
    biases values upward, and ``b < 0.5`` biases values downward.

    Args:
        x: Input value (clamped to ``[0, 1]``)
        b: Bias control parameter in ``(0, 1)`` (clamped away from 0 and 1
            to avoid 0/0 singularities at the endpoints)

    Returns:
        Biased value in ``[0, 1]``
    """
    sh.t = x.saturate()
    sh.bc = b.clamp(1e-6, 0.999999)
    sh.bx = sh.bc * sh.t
    sh.return_(
        sh.bx / ((sh.Float(1.0) - sh.bc) * (sh.Float(1.0) - sh.t) + sh.bx)
    )


@export
def gain(sh, x: 'Float', g: 'Float') -> 'Float':
    """Schlick's fast rational gain (contrast) shaping function on [0, 1].

    Applies symmetric S-curve contrast around ``0.5`` using Christophe
    Schlick's rational bias approximation (Graphics Gems IV):

        gain(x, g) = 0.5 * bias(2 * x, 1 - g)              for x < 0.5
        gain(x, g) = 1.0 - 0.5 * bias(2 * (1 - x), 1 - g)  for x >= 0.5

    ``g = 0.5`` is the identity, ``g > 0.5`` steepens the transition through
    ``0.5`` (higher contrast), and ``g < 0.5`` flattens it (lower contrast).

    Args:
        x: Input value (clamped to ``[0, 1]``)
        g: Gain control parameter in ``(0, 1)`` (clamped away from 0 and 1
            to avoid 0/0 singularities)

    Returns:
        Shaped value in ``[0, 1]``
    """
    sh.t = x.saturate()
    sh.b = (sh.Float(1.0) - g).clamp(1e-6, 0.999999)
    with sh.if_(sh.t < 0.5):
        sh.u = sh.t * 2.0
        sh.bu = sh.b * sh.u
        sh.return_(
            sh.bu / ((sh.Float(1.0) - sh.b) * (sh.Float(1.0) - sh.u) + sh.bu)
            * 0.5
        )
    sh.u = (sh.Float(1.0) - sh.t) * 2.0
    sh.bu = sh.b * sh.u
    sh.return_(
        sh.Float(1.0)
        - sh.bu / ((sh.Float(1.0) - sh.b) * (sh.Float(1.0) - sh.u) + sh.bu)
        * 0.5
    )


@export
def pulse(
    sh,
    edge0: 'Float',
    edge1: 'Float',
    x: 'Float',
) -> 'Float':
    """Hard rectangular pulse returning 1 on [edge0, edge1) and 0 elsewhere.

    Evaluated as ``step(edge0, x) - step(edge1, x)``.

    Args:
        edge0: Rising edge where pulse turns on
        edge1: Falling edge where pulse turns off (``edge1 >= edge0``)
        x: Input value

    Returns:
        ``1.0`` when ``edge0 <= x < edge1``, ``0.0`` otherwise
    """
    sh.return_(edge0.step(x) - edge1.step(x))


@export
def smooth_pulse(
    sh,
    edge0: 'Float',
    edge1: 'Float',
    edge2: 'Float',
    edge3: 'Float',
    x: 'Float',
) -> 'Float':
    """Smooth trapezoidal pulse between [edge0, edge1] and [edge2, edge3].

    Rises smoothly over ``[edge0, edge1]`` and falls over ``[edge2, edge3]``,
    evaluated as ``smoothstep(edge0, edge1, x) - smoothstep(edge2, edge3, x)``.

    Args:
        edge0: Start of rising transition
        edge1: End of rising transition (plateau begins)
        edge2: Start of falling transition (plateau ends)
        edge3: End of falling transition
        x: Input value

    Returns:
        Smooth window value in ``[0, 1]`` for
        ``edge0 <= edge1 <= edge2 <= edge3``
    """
    sh.return_(x.smoothstep(edge0, edge1) - x.smoothstep(edge2, edge3))


@export
def wave_triangle(sh, x: 'Float') -> 'Float':
    """Periodic unit-period triangle wave in [0, 1].

    Starts at ``0.0`` at integer ``x``, rises linearly to ``1.0`` at half
    integers, and falls linearly back to ``0.0`` at the next integer:
    ``1 - |2 * fract(x) - 1|``.

    Args:
        x: Input phase (period 1)

    Returns:
        Triangle wave value in ``[0, 1]``
    """
    sh.t = x - x.floor()
    sh.return_(sh.Float(1.0) - (sh.t * 2.0 - 1.0).abs())


@export
def wave_sawtooth(sh, x: 'Float') -> 'Float':
    """Periodic unit-period sawtooth wave in [0, 1).

    Ramps linearly from ``0.0`` to ``1.0`` over each unit interval:
    ``x - floor(x)``.

    Args:
        x: Input phase (period 1)

    Returns:
        Sawtooth wave value in ``[0, 1)``
    """
    sh.return_(x - x.floor())


@export
def wave_square(
    sh,
    x: 'Float',
    duty: 'Float' = 0.5,
) -> 'Float':
    """Periodic unit-period square wave in {0, 1} with configurable duty cycle.

    Returns ``1.0`` when ``x - floor(x) < duty`` and ``0.0`` otherwise,
    evaluated branchlessly as ``1.0 - step(duty, x - floor(x))``.

    Args:
        x: Input phase (period 1)
        duty: High-state fraction per period in ``[0, 1]`` (default ``0.5``)

    Returns:
        Square wave value (``1.0`` or ``0.0``)
    """
    sh.t = x - x.floor()
    sh.return_(sh.Float(1.0) - duty.step(sh.t))
