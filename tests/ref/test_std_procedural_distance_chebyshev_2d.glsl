#version 450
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

void main()
{
}

