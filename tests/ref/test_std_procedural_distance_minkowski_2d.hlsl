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
float distance_minkowski_2d(float2 a, float2 b, float p)
{
	float2 d = abs(a - b);
	return pow(pow(d.x, p) + pow(d.y, p), 1.0 / p);
}

void main()
{
}

