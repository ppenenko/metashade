void mx_metashade_luminance_color3(vec3 in_, vec3 lumacoeffs, out vec3 out_)
{
	out_ = vec3(dot(in_, lumacoeffs));
}

void mx_metashade_luminance_color4(vec4 in_, vec3 lumacoeffs, out vec4 out_)
{
	out_ = vec4(vec3(dot(in_.rgb, lumacoeffs)), in_.a);
}

vec3 mx_metashade_rgbtohsv(vec3 c)
{
	float r = c.r;
	float g = c.g;
	float b = c.b;
	float mincomp = min(r, min(g, b));
	float maxcomp = max(r, max(g, b));
	float delta = maxcomp - mincomp;
	float h = 0.0;
	float s = 0.0;
	float v = maxcomp;
	if (maxcomp > 0.0)
	{
		s = delta / maxcomp;
	}
	if (s > 0.0)
	{
		if (r >= maxcomp)
		{
			h = (g - b) / delta;
		}
		else
		{
			if (g >= maxcomp)
			{
				h = 2.0 + ((b - r) / delta);
			}
			else
			{
				h = 4.0 + ((r - g) / delta);
			}
		}
		h *= 0.16666666666666666;
		if (h < 0.0)
		{
			h += 1.0;
		}
	}
	return vec3(h, s, v);
}

void mx_metashade_rgbtohsv_color3(vec3 in_, out vec3 out_)
{
	out_ = mx_metashade_rgbtohsv(in_);
}

void mx_metashade_rgbtohsv_color4(vec4 in_, out vec4 out_)
{
	out_ = vec4(mx_metashade_rgbtohsv(in_.rgb), in_.a);
}

vec3 mx_metashade_hsvtorgb(vec3 hsv)
{
	float h = hsv.r;
	float s = hsv.g;
	float v = hsv.b;
	if (s < 0.0001)
	{
		return vec3(v, v, v);
	}
	h = (h - floor(h)) * 6.0;
	float hi = floor(h);
	float f = h - hi;
	float p = v * (1.0 - s);
	float q = v * (1.0 - (s * f));
	float t = v * (1.0 - (s * (1.0 - f)));
	if (hi < 1.0)
	{
		return vec3(v, t, p);
	}
	if (hi < 2.0)
	{
		return vec3(q, v, p);
	}
	if (hi < 3.0)
	{
		return vec3(p, v, t);
	}
	if (hi < 4.0)
	{
		return vec3(p, q, v);
	}
	if (hi < 5.0)
	{
		return vec3(t, p, v);
	}
	return vec3(v, p, q);
}

void mx_metashade_hsvtorgb_color3(vec3 in_, out vec3 out_)
{
	out_ = mx_metashade_hsvtorgb(in_);
}

void mx_metashade_hsvtorgb_color4(vec4 in_, out vec4 out_)
{
	out_ = vec4(mx_metashade_hsvtorgb(in_.rgb), in_.a);
}

float mx_metashade_smoothstep_scalar(float val, float low, float high)
{
	if (val >= high)
	{
		return 1.0;
	}
	if (val <= low)
	{
		return 0.0;
	}
	return smoothstep(low, high, val);
}

void mx_metashade_smoothstep_float(float in_, float low, float high, out float out_)
{
	out_ = mx_metashade_smoothstep_scalar(in_, low, high);
}

void mx_metashade_smoothstep_color3(vec3 in_, vec3 low, vec3 high, out vec3 out_)
{
	out_ = vec3(mx_metashade_smoothstep_scalar(in_.r, low.r, high.r), mx_metashade_smoothstep_scalar(in_.g, low.g, high.g), mx_metashade_smoothstep_scalar(in_.b, low.b, high.b));
}

void mx_metashade_smoothstep_color4(vec4 in_, vec4 low, vec4 high, out vec4 out_)
{
	out_ = vec4(vec3(mx_metashade_smoothstep_scalar(in_.rgb.r, low.rgb.r, high.rgb.r), mx_metashade_smoothstep_scalar(in_.rgb.g, low.rgb.g, high.rgb.g), mx_metashade_smoothstep_scalar(in_.rgb.b, low.rgb.b, high.rgb.b)), mx_metashade_smoothstep_scalar(in_.a, low.a, high.a));
}

void mx_metashade_smoothstep_vector2(vec2 in_, vec2 low, vec2 high, out vec2 out_)
{
	out_ = vec2(mx_metashade_smoothstep_scalar(in_.x, low.x, high.x), mx_metashade_smoothstep_scalar(in_.y, low.y, high.y));
}

void mx_metashade_smoothstep_vector3(vec3 in_, vec3 low, vec3 high, out vec3 out_)
{
	out_ = vec3(mx_metashade_smoothstep_scalar(in_.x, low.x, high.x), mx_metashade_smoothstep_scalar(in_.y, low.y, high.y), mx_metashade_smoothstep_scalar(in_.z, low.z, high.z));
}

void mx_metashade_smoothstep_vector4(vec4 in_, vec4 low, vec4 high, out vec4 out_)
{
	out_ = vec4(mx_metashade_smoothstep_scalar(in_.x, low.x, high.x), mx_metashade_smoothstep_scalar(in_.y, low.y, high.y), mx_metashade_smoothstep_scalar(in_.z, low.z, high.z), mx_metashade_smoothstep_scalar(in_.w, low.w, high.w));
}

