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
Gabor noise matching Open Shading Language's unfiltered ``noise("gabor", ...)``.

On OSL targets, delegates directly to OSL's built-in ``noise("gabor", ...)``
with ``"do_filter", 0``.
On GLSL and HLSL targets, emits a faithful port of OSL's unfiltered 3D Gabor
noise implementation (``src/liboslnoise/gabornoise.h`` and
``src/liboslnoise/gabornoise.cpp``), with ``gabor2d`` slicing 3D at ``z = 0``.
"""

import math
from metashade.modules import export
from metashade.std.procedural import _bjhash

# OSL Gabor noise constants (src/liboslnoise/gabornoise.h & gabornoise.cpp)
_GABOR_FREQUENCY = 2.0
_GABOR_TRUNCATE = 0.02
_SQRT_PI_OVER_LN2 = 2.128934
_TWO_PI = 2.0 * math.pi
_FOUR_THIRDS_PI = 1.33333 * math.pi
_FOUR_SQRT2 = 4.0 * math.sqrt(2.0)

# OSL fast_rng LCG parameters (Borosh & Niederreiter 1983)
_LCG_MULTIPLIER = 3039177861
# float(UINT_MAX) in IEEE 754 single precision rounds 2^32 - 1 to 2^32.
_UINT_MAX_AS_FLOAT = 4294967296.0


def _next_rng(sh):
    """Advance ``sh.rng_seed`` in place and return a uniform float in [0, 1]."""
    sh.rng_seed *= _LCG_MULTIPLIER
    return sh.rng_seed.static_cast(sh.Float) / _UINT_MAX_AS_FLOAT


def _emit_gabor3d(
    sh,
    position,
    anisotropic,
    direction,
    bandwidth,
    impulses,
):
    sh.bw = bandwidth.clamp(0.01, 100.0)
    sh.two_to_bw = sh.bw.exp2()
    sh.a = (
        sh.Float(_GABOR_FREQUENCY)
        * ((sh.two_to_bw - 1.0) / (sh.two_to_bw + 1.0))
        * _SQRT_PI_OVER_LN2
    )
    sh.radius = (-sh.Float(_GABOR_TRUNCATE).log() / math.pi).sqrt() / sh.a
    sh.radius2 = sh.radius * sh.radius
    sh.radius3 = sh.radius2 * sh.radius
    sh.radius_inv = sh.Float(1.0) / sh.radius

    sh.clamped_impulses = impulses.clamp(1.0, 32.0)
    sh.lambda_ = sh.clamped_impulses / (sh.radius3 * _FOUR_THIRDS_PI)
    sh.sqrt_lambda_inv = sh.Float(1.0) / sh.lambda_.sqrt()
    sh.poisson_g = (-(sh.lambda_ * sh.radius3)).exp()
    sh.neg_pi_a2 = sh.Float(-math.pi) * (sh.a * sh.a)

    sh.x_g = position * sh.radius_inv
    sh.floor_x_g = sh.x_g.floor()
    sh.x_c = sh.x_g - sh.floor_x_g
    sh.sum = sh.Float(0.0)

    rng_init_seed = _bjhash.inthash_seed(4)

    with sh.for_(k=(-1, 2)):
        with sh.for_(j=(-1, 2)):
            with sh.for_(i=(-1, 2)):
                sh.c = sh.Float3((
                    sh.i.static_cast(sh.Float),
                    sh.j.static_cast(sh.Float),
                    sh.k.static_cast(sh.Float),
                ))
                sh.c_i = sh.floor_x_g + sh.c
                sh.x_c_i = sh.x_c - sh.c

                # Seed fast_rng with OSL's 4-key inthash(ifloor(c_i), seed=0).
                # Cast via Int3 -> bit_cast(UInt3) to preserve two's-complement
                # wrapping for negative cell coordinates without GPU UB.
                sh.c_i_u = (
                    sh.c_i.floor().static_cast(sh.Int3).bit_cast(sh.UInt3)
                )
                sh.hash_a = sh.UInt(rng_init_seed) + sh.c_i_u.x
                sh.hash_b = sh.UInt(rng_init_seed) + sh.c_i_u.y
                sh.hash_c = sh.UInt(rng_init_seed) + sh.c_i_u.z
                _bjhash.bjmix(sh.hash_a, sh.hash_b, sh.hash_c)
                _bjhash.bjfinal(sh.hash_a, sh.hash_b, sh.hash_c)
                sh.rng_seed = sh.hash_c
                with sh.if_(sh.rng_seed == 0):
                    sh.rng_seed = 1

                # Poisson draw with mean = lambda * radius^3
                sh.n_impulses = sh.Int(0)
                sh.poisson_t = _next_rng(sh)
                with sh.while_(sh.poisson_t > sh.poisson_g):
                    sh.n_impulses += 1
                    sh.poisson_t *= _next_rng(sh)

                with sh.for_(impulse_idx=sh.n_impulses):
                    # Match OSL's locked-down z, y, x RNG draw order.
                    sh.z_rng = _next_rng(sh)
                    sh.y_rng = _next_rng(sh)
                    sh.x_rng = _next_rng(sh)
                    sh.x_i_c = sh.Float3((sh.x_rng, sh.y_rng, sh.z_rng))
                    sh.x_k_i = sh.radius * (sh.x_c_i - sh.x_i_c)

                    sh.omega = sh.Float3(0.0)
                    with sh.if_(anisotropic == 1):
                        sh.omega = direction
                    with sh.else_():
                        with sh.if_(anisotropic == 0):
                            sh.omega_t = _next_rng(sh) * _TWO_PI
                            sh.cos_omega_p = _next_rng(sh) * 2.0 - 1.0
                            sh.sin_omega_p = (
                                sh.Float(1.0) - sh.cos_omega_p * sh.cos_omega_p
                            ).max(0.0).sqrt()
                            sh.omega = sh.Float3((
                                sh.omega_t.cos() * sh.sin_omega_p,
                                sh.omega_t.sin() * sh.sin_omega_p,
                                sh.cos_omega_p,
                            )).normalize()
                        with sh.else_():
                            sh.omega_r = direction.length()
                            sh.omega_t = _next_rng(sh) * _TWO_PI
                            sh.omega = sh.omega_r * sh.Float3((
                                sh.omega_t.cos(),
                                sh.omega_t.sin(),
                                0.0,
                            ))
                    sh.phi = _next_rng(sh) * _TWO_PI

                    sh.dist2 = sh.x_k_i.dot(sh.x_k_i)
                    with sh.if_(sh.dist2 < sh.radius2):
                        sh.g = (sh.neg_pi_a2 * sh.dist2).exp()
                        sh.h = (
                            sh.omega.dot(sh.x_k_i) * _TWO_PI + sh.phi
                        ).cos()
                        sh.sum += sh.g * sh.h

    sh.result = sh.sum * sh.sqrt_lambda_inv
    sh.gabor_variance = sh.Float(1.0) / (
        sh.Float(_FOUR_SQRT2) * (sh.a * sh.a * sh.a)
    )
    sh.scale = (
        sh.Float(1.0) / (sh.Float(3.0) * sh.gabor_variance.sqrt())
    ) * 0.5
    sh.return_(sh.result * sh.scale)


@export
def gabor2d(
    sh,
    texcoord: 'Float2',
    anisotropic: 'Int' = 0,
    direction: 'Float3' = (1.0, 0.0, 0.0),
    bandwidth: 'Float' = 1.0,
    impulses: 'Float' = 16.0,
) -> 'Float':
    """
    2D Gabor noise matching OSL's unfiltered noise("gabor", x, y, ...).

    Args:
        texcoord: 2D input coordinates
        anisotropic: 0 for isotropic, 1 for anisotropic, 2 for hybrid
        direction: Anisotropy direction vector
        bandwidth: Spectral bandwidth in octaves (clamped to [0.01, 100])
        impulses: Average impulses per kernel (clamped to [1, 32])
    """
    if hasattr(sh, 'noise'):
        sh.return_(sh.noise(
            'gabor',
            texcoord.x,
            texcoord.y,
            anisotropic=anisotropic,
            direction=direction,
            bandwidth=bandwidth,
            impulses=impulses,
            do_filter=0,
        ))
        return

    sh.p = sh.Float3((texcoord.x, texcoord.y, 0.0))
    _emit_gabor3d(sh, sh.p, anisotropic, direction, bandwidth, impulses)


@export
def gabor3d(
    sh,
    position: 'Float3',
    anisotropic: 'Int' = 0,
    direction: 'Float3' = (1.0, 0.0, 0.0),
    bandwidth: 'Float' = 1.0,
    impulses: 'Float' = 16.0,
) -> 'Float':
    """
    3D Gabor noise matching OSL's unfiltered noise("gabor", point, ...).

    Args:
        position: 3D input position
        anisotropic: 0 for isotropic, 1 for anisotropic, 2 for hybrid
        direction: Anisotropy direction vector
        bandwidth: Spectral bandwidth in octaves (clamped to [0.01, 100])
        impulses: Average impulses per kernel (clamped to [1, 32])
    """
    if hasattr(sh, 'noise'):
        sh.return_(sh.noise(
            'gabor',
            position,
            anisotropic=anisotropic,
            direction=direction,
            bandwidth=bandwidth,
            impulses=impulses,
            do_filter=0,
        ))
        return

    _emit_gabor3d(sh, position, anisotropic, direction, bandwidth, impulses)
