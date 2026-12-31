#version 450
layout (set = 0, binding = 0) uniform cb
{
	vec4 g_f4A;
	vec4 g_f4B;
	vec4 g_f4C;
	vec4 g_f4D;
};

layout(location = 0) out vec4 out_f4Color;
void main()
{
	if (g_f4A.x > 0.0)
	{
		out_f4Color = g_f4B;
		if (g_f4A.y > 0.0)
		{
			out_f4Color = g_f4D;
			return;
		}
		return;
	}
	out_f4Color = g_f4C;
	return;
}

