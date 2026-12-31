// Chebyshev (L-infinity / chessboard) distance between two 3D points.
// 
// Args:
// a: First 3D point
// b: Second 3D point
// 
// Returns:
// Chebyshev distance ``max(|a.x - b.x|, |a.y - b.y|, |a.z - b.z|)``
//
float distance_chebyshev_3d(float3 a, float3 b)
{
	float3 d = abs(a - b);
	return max(max(d.x, d.y), d.z);
}

void main()
{
}

