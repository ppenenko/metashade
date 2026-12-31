#version 450
layout (set = 0, binding = 0) uniform cb
{
	vec4 g_f4A;
	vec4 g_f4B;
	vec3 g_f3C;
};

vec4 func(vec4 a, vec3 c)
{
	return a + vec4(c, 1.0);
}

layout(location = 0) out vec4 out_f4Color;
void main()
{
	vec4 c = func(g_f4A, g_f3C);
	out_f4Color = c;
}

