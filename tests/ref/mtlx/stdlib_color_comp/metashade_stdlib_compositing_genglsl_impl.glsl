float mx_metashade_burn_scalar(float fg, float bg, float mixval)
{
	if (abs(fg) < 1e-08)
	{
		return 0.0;
	}
	return (mixval * (1.0 - ((1.0 - bg) / fg))) + ((1.0 - mixval) * bg);
}

void mx_metashade_burn_float(float fg, float bg, float mixval, out float out_)
{
	out_ = mx_metashade_burn_scalar(fg, bg, mixval);
}

void mx_metashade_burn_color3(vec3 fg, vec3 bg, float mixval, out vec3 out_)
{
	out_ = vec3(mx_metashade_burn_scalar(fg.r, bg.r, mixval), mx_metashade_burn_scalar(fg.g, bg.g, mixval), mx_metashade_burn_scalar(fg.b, bg.b, mixval));
}

void mx_metashade_burn_color4(vec4 fg, vec4 bg, float mixval, out vec4 out_)
{
	out_ = vec4(vec3(mx_metashade_burn_scalar(fg.rgb.r, bg.rgb.r, mixval), mx_metashade_burn_scalar(fg.rgb.g, bg.rgb.g, mixval), mx_metashade_burn_scalar(fg.rgb.b, bg.rgb.b, mixval)), mx_metashade_burn_scalar(fg.a, bg.a, mixval));
}

float mx_metashade_dodge_scalar(float fg, float bg, float mixval)
{
	float one_minus_fg = 1.0 - fg;
	if (abs(one_minus_fg) < 1e-08)
	{
		return 0.0;
	}
	return (mixval * (bg / one_minus_fg)) + ((1.0 - mixval) * bg);
}

void mx_metashade_dodge_float(float fg, float bg, float mixval, out float out_)
{
	out_ = mx_metashade_dodge_scalar(fg, bg, mixval);
}

void mx_metashade_dodge_color3(vec3 fg, vec3 bg, float mixval, out vec3 out_)
{
	out_ = vec3(mx_metashade_dodge_scalar(fg.r, bg.r, mixval), mx_metashade_dodge_scalar(fg.g, bg.g, mixval), mx_metashade_dodge_scalar(fg.b, bg.b, mixval));
}

void mx_metashade_dodge_color4(vec4 fg, vec4 bg, float mixval, out vec4 out_)
{
	out_ = vec4(vec3(mx_metashade_dodge_scalar(fg.rgb.r, bg.rgb.r, mixval), mx_metashade_dodge_scalar(fg.rgb.g, bg.rgb.g, mixval), mx_metashade_dodge_scalar(fg.rgb.b, bg.rgb.b, mixval)), mx_metashade_dodge_scalar(fg.a, bg.a, mixval));
}

void mx_metashade_disjointover_color4(vec4 fg, vec4 bg, float mixval, out vec4 out_)
{
	float summed_alpha = fg.a + bg.a;
	vec3 res_rgb = vec3(0.0);
	if (summed_alpha <= 1.0)
	{
		res_rgb = fg.rgb + bg.rgb;
	}
	else
	{
		if (abs(bg.a) < 1e-08)
		{
			res_rgb = vec3(0.0);
		}
		else
		{
			float x = (1.0 - fg.a) / bg.a;
			res_rgb = fg.rgb + (bg.rgb * x);
		}
	}
	float res_a = min(summed_alpha, 1.0);
	float one_minus_mix = 1.0 - mixval;
	out_ = vec4((res_rgb * mixval) + (one_minus_mix * bg.rgb), (res_a * mixval) + (one_minus_mix * bg.a));
}

void mx_metashade_premult_color4(vec4 in_, out vec4 out_)
{
	out_ = vec4(in_.rgb * in_.a, in_.a);
}

void mx_metashade_unpremult_color4(vec4 in_, out vec4 out_)
{
	if (in_.a == 0.0)
	{
		out_ = in_;
	}
	else
	{
		out_ = vec4(in_.rgb / in_.a, in_.a);
	}
}

