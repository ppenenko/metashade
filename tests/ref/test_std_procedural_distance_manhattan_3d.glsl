#version 450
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

void main()
{
}

