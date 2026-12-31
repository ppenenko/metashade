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
Distance metrics for 2D and 3D procedural patterns.

Provides Euclidean (and squared Euclidean), Manhattan (L1), Chebyshev (L-inf),
and generalized Minkowski (Lp) distance functions suitable for composing into
Worley/Voronoi/cellular noise and geometric pattern generators.
"""

from metashade.modules import export


@export
def distance_euclidean_sq_2d(sh, a: 'Float2', b: 'Float2') -> 'Float':
    """Squared Euclidean (L2^2) distance between two 2D points.

    Avoids the square root when only distance ordering or comparisons are
    needed, such as nearest-feature selection in Worley/Voronoi noise.

    Args:
        a: First 2D point
        b: Second 2D point

    Returns:
        Squared Euclidean distance ``(a.x - b.x)^2 + (a.y - b.y)^2``
    """
    sh.d = a - b
    sh.return_(sh.d.dot(sh.d))


@export
def distance_euclidean_2d(sh, a: 'Float2', b: 'Float2') -> 'Float':
    """Euclidean (L2) distance between two 2D points.

    Args:
        a: First 2D point
        b: Second 2D point

    Returns:
        Euclidean distance ``sqrt((a.x - b.x)^2 + (a.y - b.y)^2)``
    """
    sh.d = a - b
    sh.return_(sh.d.dot(sh.d).sqrt())


@export
def distance_manhattan_2d(sh, a: 'Float2', b: 'Float2') -> 'Float':
    """Manhattan (L1 / taxicab) distance between two 2D points.

    Args:
        a: First 2D point
        b: Second 2D point

    Returns:
        Manhattan distance ``|a.x - b.x| + |a.y - b.y|``
    """
    sh.d = (a - b).abs()
    sh.return_(sh.d.x + sh.d.y)


@export
def distance_chebyshev_2d(sh, a: 'Float2', b: 'Float2') -> 'Float':
    """Chebyshev (L-infinity / chessboard) distance between two 2D points.

    Args:
        a: First 2D point
        b: Second 2D point

    Returns:
        Chebyshev distance ``max(|a.x - b.x|, |a.y - b.y|)``
    """
    sh.d = (a - b).abs()
    sh.return_(sh.d.x.max(sh.d.y))


@export
def distance_minkowski_2d(
    sh,
    a: 'Float2',
    b: 'Float2',
    p: 'Float' = 2.0,
) -> 'Float':
    """Minkowski (Lp) distance between two 2D points.

    Generalizes Manhattan (``p = 1``), Euclidean (``p = 2``), and approaches
    Chebyshev as ``p -> infinity``. Requires ``p > 0``.

    Args:
        a: First 2D point
        b: Second 2D point
        p: Minkowski exponent (must be positive)

    Returns:
        Minkowski distance ``(|a.x - b.x|^p + |a.y - b.y|^p)^(1/p)``
    """
    sh.d = (a - b).abs()
    sh.return_(
        (sh.d.x.pow(p) + sh.d.y.pow(p)).pow(sh.Float(1.0) / p)
    )


@export
def distance_euclidean_sq_3d(sh, a: 'Float3', b: 'Float3') -> 'Float':
    """Squared Euclidean (L2^2) distance between two 3D points.

    Avoids the square root when only distance ordering or comparisons are
    needed, such as nearest-feature selection in 3D Worley/Voronoi noise.

    Args:
        a: First 3D point
        b: Second 3D point

    Returns:
        Squared Euclidean distance
        ``(a.x - b.x)^2 + (a.y - b.y)^2 + (a.z - b.z)^2``
    """
    sh.d = a - b
    sh.return_(sh.d.dot(sh.d))


@export
def distance_euclidean_3d(sh, a: 'Float3', b: 'Float3') -> 'Float':
    """Euclidean (L2) distance between two 3D points.

    Args:
        a: First 3D point
        b: Second 3D point

    Returns:
        Euclidean distance
        ``sqrt((a.x - b.x)^2 + (a.y - b.y)^2 + (a.z - b.z)^2)``
    """
    sh.d = a - b
    sh.return_(sh.d.dot(sh.d).sqrt())


@export
def distance_manhattan_3d(sh, a: 'Float3', b: 'Float3') -> 'Float':
    """Manhattan (L1 / taxicab) distance between two 3D points.

    Args:
        a: First 3D point
        b: Second 3D point

    Returns:
        Manhattan distance ``|a.x - b.x| + |a.y - b.y| + |a.z - b.z|``
    """
    sh.d = (a - b).abs()
    sh.return_(sh.d.x + sh.d.y + sh.d.z)


@export
def distance_chebyshev_3d(sh, a: 'Float3', b: 'Float3') -> 'Float':
    """Chebyshev (L-infinity / chessboard) distance between two 3D points.

    Args:
        a: First 3D point
        b: Second 3D point

    Returns:
        Chebyshev distance ``max(|a.x - b.x|, |a.y - b.y|, |a.z - b.z|)``
    """
    sh.d = (a - b).abs()
    sh.return_(sh.d.x.max(sh.d.y).max(sh.d.z))


@export
def distance_minkowski_3d(
    sh,
    a: 'Float3',
    b: 'Float3',
    p: 'Float' = 2.0,
) -> 'Float':
    """Minkowski (Lp) distance between two 3D points.

    Generalizes Manhattan (``p = 1``), Euclidean (``p = 2``), and approaches
    Chebyshev as ``p -> infinity``. Requires ``p > 0``.

    Args:
        a: First 3D point
        b: Second 3D point
        p: Minkowski exponent (must be positive)

    Returns:
        Minkowski distance
        ``(|a.x - b.x|^p + |a.y - b.y|^p + |a.z - b.z|^p)^(1/p)``
    """
    sh.d = (a - b).abs()
    sh.return_(
        (sh.d.x.pow(p) + sh.d.y.pow(p) + sh.d.z.pow(p)).pow(sh.Float(1.0) / p)
    )
