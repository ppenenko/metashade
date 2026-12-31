// Rotate a vector2 value about the origin (degrees).
//
void mx_metashade_rotate2d_vector2(vec2 in_, float amount, out vec2 out_)
{
	float rotation_radians = radians(amount);
	float sa = sin(rotation_radians);
	float ca = cos(rotation_radians);
	out_ = vec2((ca * in_.x) + (sa * in_.y), (-sa * in_.x) + (ca * in_.y));
}

// Rotate a vector3 value about an axis using Rodrigues formula.
//
void mx_metashade_rotate3d_vector3(vec3 in_, float amount, vec3 axis, out vec3 out_)
{
	vec3 n_axis = normalize(axis);
	float rotation_radians = radians(amount);
	float s = sin(rotation_radians);
	float c = cos(rotation_radians);
	float oc = 1.0 - c;
	out_ = ((in_ * c) + (cross(in_, n_axis) * s)) + ((n_axis * dot(n_axis, in_)) * oc);
}

// Transform a tangent-space normalmap sample with vector2 scale into world space.
//
void mx_metashade_normalmap_vector2(vec3 in_, vec2 scale, vec3 normal, vec3 tangent, vec3 bitangent, out vec3 out_)
{
	vec3 v = vec3(0.0, 0.0, 1.0);
	if (dot(in_, in_) != 0.0)
	{
		v = (2.0 * in_) - vec3(1.0);
	}
	vec3 mapped = (((tangent * v.x) * scale.x) + ((bitangent * v.y) * scale.y)) + (normal * v.z);
	out_ = normalize(mapped);
}

// Transform a tangent-space normalmap sample with float scale into world space.
//
void mx_metashade_normalmap_float(vec3 in_, float scale, vec3 normal, vec3 tangent, vec3 bitangent, out vec3 out_)
{
	mx_metashade_normalmap_vector2(in_, vec2(scale, scale), normal, tangent, bitangent, out_);
}

// Transform a vector2 by a matrix33 (homogeneous z = 1).
//
void mx_metashade_transformmatrix_vector2M3(vec2 in_, mat3 mat, out vec2 out_)
{
	vec3 res = mat * vec3(in_.x, in_.y, 1.0);
	out_ = vec2(res.x, res.y);
}

// Transform a vector3 by a matrix44 (homogeneous w = 1).
//
void mx_metashade_transformmatrix_vector3M4(vec3 in_, mat4 mat, out vec3 out_)
{
	vec4 res = mat * vec4(in_.x, in_.y, in_.z, 1.0);
	out_ = vec3(res.x, res.y, res.z);
}

// Create a matrix33 from three vector3 rows.
//
void mx_metashade_creatematrix_vector3_matrix33(vec3 in1, vec3 in2, vec3 in3, out mat3 out_)
{
	out_ = mat3(in1.x, in1.y, in1.z, in2.x, in2.y, in2.z, in3.x, in3.y, in3.z);
}

// Create an affine matrix44 from four vector3 rows.
//
void mx_metashade_creatematrix_vector3_matrix44(vec3 in1, vec3 in2, vec3 in3, vec3 in4, out mat4 out_)
{
	out_ = mat4(in1.x, in1.y, in1.z, 0.0, in2.x, in2.y, in2.z, 0.0, in3.x, in3.y, in3.z, 0.0, in4.x, in4.y, in4.z, 1.0);
}

// Create a matrix44 from four vector4 rows.
//
void mx_metashade_creatematrix_vector4_matrix44(vec4 in1, vec4 in2, vec4 in3, vec4 in4, out mat4 out_)
{
	out_ = mat4(in1.x, in1.y, in1.z, in1.w, in2.x, in2.y, in2.z, in2.w, in3.x, in3.y, in3.z, in3.w, in4.x, in4.y, in4.z, in4.w);
}

