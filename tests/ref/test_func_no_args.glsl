#version 450
layout (set = 0, binding = 0) uniform cb
{
	vec4 g_f4A;
	vec4 g_f4B;
	vec3 g_f3C;
};

vec4 getA0();

vec4 getA1();

vec4 getA2()
{
	return g_f4A;
}

vec4 getA3()
{
	return g_f4A;
}

layout(location = 0) out vec4 out_f4Color;
void main()
{
	out_f4Color = getA2() + getA3();
}

