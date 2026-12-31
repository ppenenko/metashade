#version 450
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

void main()
{
}

