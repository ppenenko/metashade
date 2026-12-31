#version 450
// Squared Euclidean (L2^2) distance between two 2D points.
// 
// Avoids the square root when only distance ordering or comparisons are
// needed, such as nearest-feature selection in Worley/Voronoi noise.
// 
// Args:
// a: First 2D point
// b: Second 2D point
// 
// Returns:
// Squared Euclidean distance ``(a.x - b.x)^2 + (a.y - b.y)^2``
//
float distance_euclidean_sq_2d(vec2 a, vec2 b)
{
	vec2 d = a - b;
	return dot(d, d);
}

// Euclidean (L2) distance between two 2D points.
// 
// Args:
// a: First 2D point
// b: Second 2D point
// 
// Returns:
// Euclidean distance ``sqrt((a.x - b.x)^2 + (a.y - b.y)^2)``
//
float distance_euclidean_2d(vec2 a, vec2 b)
{
	vec2 d = a - b;
	return sqrt(dot(d, d));
}

// Manhattan (L1 / taxicab) distance between two 2D points.
// 
// Args:
// a: First 2D point
// b: Second 2D point
// 
// Returns:
// Manhattan distance ``|a.x - b.x| + |a.y - b.y|``
//
float distance_manhattan_2d(vec2 a, vec2 b)
{
	vec2 d = abs(a - b);
	return d.x + d.y;
}

// Chebyshev (L-infinity / chessboard) distance between two 2D points.
// 
// Args:
// a: First 2D point
// b: Second 2D point
// 
// Returns:
// Chebyshev distance ``max(|a.x - b.x|, |a.y - b.y|)``
//
float distance_chebyshev_2d(vec2 a, vec2 b)
{
	vec2 d = abs(a - b);
	return max(d.x, d.y);
}

// Minkowski (Lp) distance between two 2D points.
// 
// Generalizes Manhattan (``p = 1``), Euclidean (``p = 2``), and approaches
// Chebyshev as ``p -> infinity``. Requires ``p > 0``.
// 
// Args:
// a: First 2D point
// b: Second 2D point
// p: Minkowski exponent (must be positive)
// 
// Returns:
// Minkowski distance ``(|a.x - b.x|^p + |a.y - b.y|^p)^(1/p)``
//
float distance_minkowski_2d(vec2 a, vec2 b, float p)
{
	vec2 d = abs(a - b);
	return pow(pow(d.x, p) + pow(d.y, p), 1.0 / p);
}

// Squared Euclidean (L2^2) distance between two 3D points.
// 
// Avoids the square root when only distance ordering or comparisons are
// needed, such as nearest-feature selection in 3D Worley/Voronoi noise.
// 
// Args:
// a: First 3D point
// b: Second 3D point
// 
// Returns:
// Squared Euclidean distance
// ``(a.x - b.x)^2 + (a.y - b.y)^2 + (a.z - b.z)^2``
//
float distance_euclidean_sq_3d(vec3 a, vec3 b)
{
	vec3 d = a - b;
	return dot(d, d);
}

// Euclidean (L2) distance between two 3D points.
// 
// Args:
// a: First 3D point
// b: Second 3D point
// 
// Returns:
// Euclidean distance
// ``sqrt((a.x - b.x)^2 + (a.y - b.y)^2 + (a.z - b.z)^2)``
//
float distance_euclidean_3d(vec3 a, vec3 b)
{
	vec3 d = a - b;
	return sqrt(dot(d, d));
}

// Manhattan (L1 / taxicab) distance between two 3D points.
// 
// Args:
// a: First 3D point
// b: Second 3D point
// 
// Returns:
// Manhattan distance ``|a.x - b.x| + |a.y - b.y| + |a.z - b.z|``
//
float distance_manhattan_3d(vec3 a, vec3 b)
{
	vec3 d = abs(a - b);
	return (d.x + d.y) + d.z;
}

// Chebyshev (L-infinity / chessboard) distance between two 3D points.
// 
// Args:
// a: First 3D point
// b: Second 3D point
// 
// Returns:
// Chebyshev distance ``max(|a.x - b.x|, |a.y - b.y|, |a.z - b.z|)``
//
float distance_chebyshev_3d(vec3 a, vec3 b)
{
	vec3 d = abs(a - b);
	return max(max(d.x, d.y), d.z);
}

// Minkowski (Lp) distance between two 3D points.
// 
// Generalizes Manhattan (``p = 1``), Euclidean (``p = 2``), and approaches
// Chebyshev as ``p -> infinity``. Requires ``p > 0``.
// 
// Args:
// a: First 3D point
// b: Second 3D point
// p: Minkowski exponent (must be positive)
// 
// Returns:
// Minkowski distance
// ``(|a.x - b.x|^p + |a.y - b.y|^p + |a.z - b.z|^p)^(1/p)``
//
float distance_minkowski_3d(vec3 a, vec3 b, float p)
{
	vec3 d = abs(a - b);
	return pow((pow(d.x, p) + pow(d.y, p)) + pow(d.z, p), 1.0 / p);
}

float eval_all_distances(vec2 a2, vec2 b2, vec3 a3, vec3 b3, float p)
{
	float total = distance_euclidean_sq_2d(a2, b2);
	total += distance_euclidean_2d(a2, b2);
	total += distance_manhattan_2d(a2, b2);
	total += distance_chebyshev_2d(a2, b2);
	total += distance_minkowski_2d(a2, b2, p);
	total += distance_euclidean_sq_3d(a3, b3);
	total += distance_euclidean_3d(a3, b3);
	total += distance_manhattan_3d(a3, b3);
	total += distance_chebyshev_3d(a3, b3);
	total += distance_minkowski_3d(a3, b3, p);
	return total;
}

void main()
{
}

