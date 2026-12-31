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
float distance_minkowski_3d(float3 a, float3 b, float p)
{
	float3 d = abs(a - b);
	return pow((pow(d.x, p) + pow(d.y, p)) + pow(d.z, p), 1.0 / p);
}

void main()
{
}

