#version 450
// Linear ramp from 0 to 1 between edge0 and edge1, clamped to [0, 1].
// 
// Matches OSL ``stdosl.h`` ``linearstep`` semantics (named ``linear_step``
// to avoid redefining OSL's built-in ``linearstep``): handles both
// ``edge0 < edge1`` and inverted ``edge0 > edge1``, and falls back to
// ``step(edge0, x)`` when ``edge0 == edge1``.
// 
// Args:
// edge0: Lower (or starting) edge value where output reaches 0
// edge1: Upper (or ending) edge value where output reaches 1
// x: Input value
// 
// Returns:
// Clamped linear interpolation parameter in ``[0, 1]``
//
float linear_step(float edge0, float edge1, float x)
{
	if (edge0 != edge1)
	{
		return clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0);
	}
	return step(edge0, x);
}

// C2-continuous quintic Hermite interpolation between edge0 and edge1.
// 
// Uses Ken Perlin's improved fade polynomial ``6*t^5 - 15*t^4 + 10*t^3``
// (evaluated in Horner form ``t^3 * (t * (6*t - 15) + 10)``), whose first
// and second derivatives vanish at both endpoints. Falls back to
// ``step(edge0, x)`` when ``edge0 == edge1``.
// 
// Args:
// edge0: Lower (or starting) edge value where output reaches 0
// edge1: Upper (or ending) edge value where output reaches 1
// x: Input value
// 
// Returns:
// Quintic-smoothed value in ``[0, 1]``
//
float smoothstep_quintic(float edge0, float edge1, float x)
{
	if (edge0 == edge1)
	{
		return step(edge0, x);
	}
	float t = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0);
	return ((t * t) * t) * ((t * ((t * 6.0) - 15.0)) + 10.0);
}

// Clamped linear remap from [in_min, in_max] to [out_min, out_max].
// 
// Matches Houdini VEX ``fit`` and 3ds Max ``FloatRange.osl`` (clamped mode):
// clamps the normalized input parameter to ``[0, 1]`` before interpolating
// between ``out_min`` and ``out_max``. When ``in_min == in_max``, returns
// ``out_min`` for ``x < in_min`` and ``out_max`` for ``x >= in_min``.
// 
// Args:
// x: Input value
// in_min: Start of input range
// in_max: End of input range
// out_min: Start of output range
// out_max: End of output range
// 
// Returns:
// Remapped value clamped to the interval between ``out_min`` and
// ``out_max``
//
float remap(float x, float in_min, float in_max, float out_min, float out_max)
{
	if (in_min == in_max)
	{
		return mix(out_min, out_max, step(in_min, x));
	}
	float t = clamp((x - in_min) / (in_max - in_min), 0.0, 1.0);
	return mix(out_min, out_max, t);
}

// Unclamped linear remap from [in_min, in_max] to [out_min, out_max].
// 
// Extrapolates linearly outside ``[in_min, in_max]`` (like Houdini VEX
// ``efit`` and MaterialX ``remap``). Returns ``out_min`` when
// ``in_min == in_max``.
// 
// Args:
// x: Input value
// in_min: Start of input range
// in_max: End of input range
// out_min: Start of output range
// out_max: End of output range
// 
// Returns:
// Linearly remapped (and possibly extrapolated) value
//
float remap_unclamped(float x, float in_min, float in_max, float out_min, float out_max)
{
	if (in_min == in_max)
	{
		return out_min;
	}
	float t = (x - in_min) / (in_max - in_min);
	return mix(out_min, out_max, t);
}

// Schlick's fast rational bias shaping function on [0, 1].
// 
// Maps ``x`` in ``[0, 1]`` through a smooth monotonic curve passing through
// ``(0, 0)``, ``(0.5, b)``, and ``(1, 1)`` using Christophe Schlick's
// rational approximation (Graphics Gems IV):
// 
// bias(x, b) = (b * x) / ((1 - b) * (1 - x) + b * x)
// 
// which is algebraically equivalent to ``x / ((1/b - 2) * (1 - x) + 1)``
// while avoiding division by ``b``. ``b = 0.5`` is the identity, ``b > 0.5``
// biases values upward, and ``b < 0.5`` biases values downward.
// 
// Args:
// x: Input value (clamped to ``[0, 1]``)
// b: Bias control parameter in ``(0, 1)`` (clamped away from 0 and 1
// to avoid 0/0 singularities at the endpoints)
// 
// Returns:
// Biased value in ``[0, 1]``
//
float bias(float x, float b)
{
	float t = clamp(x, 0.0, 1.0);
	float bc = clamp(b, 1e-06, 0.999999);
	float bx = bc * t;
	return bx / (((1.0 - bc) * (1.0 - t)) + bx);
}

// Schlick's fast rational gain (contrast) shaping function on [0, 1].
// 
// Applies symmetric S-curve contrast around ``0.5`` using Christophe
// Schlick's rational bias approximation (Graphics Gems IV):
// 
// gain(x, g) = 0.5 * bias(2 * x, 1 - g)              for x < 0.5
// gain(x, g) = 1.0 - 0.5 * bias(2 * (1 - x), 1 - g)  for x >= 0.5
// 
// ``g = 0.5`` is the identity, ``g > 0.5`` steepens the transition through
// ``0.5`` (higher contrast), and ``g < 0.5`` flattens it (lower contrast).
// 
// Args:
// x: Input value (clamped to ``[0, 1]``)
// g: Gain control parameter in ``(0, 1)`` (clamped away from 0 and 1
// to avoid 0/0 singularities)
// 
// Returns:
// Shaped value in ``[0, 1]``
//
float gain(float x, float g)
{
	float t = clamp(x, 0.0, 1.0);
	float b = clamp(1.0 - g, 1e-06, 0.999999);
	if (t < 0.5)
	{
		float u = t * 2.0;
		float bu = b * u;
		return (bu / (((1.0 - b) * (1.0 - u)) + bu)) * 0.5;
	}
	float u = (1.0 - t) * 2.0;
	float bu = b * u;
	return 1.0 - ((bu / (((1.0 - b) * (1.0 - u)) + bu)) * 0.5);
}

// Hard rectangular pulse returning 1 on [edge0, edge1) and 0 elsewhere.
// 
// Evaluated as ``step(edge0, x) - step(edge1, x)``.
// 
// Args:
// edge0: Rising edge where pulse turns on
// edge1: Falling edge where pulse turns off (``edge1 >= edge0``)
// x: Input value
// 
// Returns:
// ``1.0`` when ``edge0 <= x < edge1``, ``0.0`` otherwise
//
float pulse(float edge0, float edge1, float x)
{
	return step(edge0, x) - step(edge1, x);
}

// Smooth trapezoidal pulse between [edge0, edge1] and [edge2, edge3].
// 
// Rises smoothly over ``[edge0, edge1]`` and falls over ``[edge2, edge3]``,
// evaluated as ``smoothstep(edge0, edge1, x) - smoothstep(edge2, edge3, x)``.
// 
// Args:
// edge0: Start of rising transition
// edge1: End of rising transition (plateau begins)
// edge2: Start of falling transition (plateau ends)
// edge3: End of falling transition
// x: Input value
// 
// Returns:
// Smooth window value in ``[0, 1]`` for
// ``edge0 <= edge1 <= edge2 <= edge3``
//
float smooth_pulse(float edge0, float edge1, float edge2, float edge3, float x)
{
	return smoothstep(edge0, edge1, x) - smoothstep(edge2, edge3, x);
}

// Periodic unit-period triangle wave in [0, 1].
// 
// Starts at ``0.0`` at integer ``x``, rises linearly to ``1.0`` at half
// integers, and falls linearly back to ``0.0`` at the next integer:
// ``1 - |2 * fract(x) - 1|``.
// 
// Args:
// x: Input phase (period 1)
// 
// Returns:
// Triangle wave value in ``[0, 1]``
//
float wave_triangle(float x)
{
	float t = x - floor(x);
	return 1.0 - abs((t * 2.0) - 1.0);
}

// Periodic unit-period sawtooth wave in [0, 1).
// 
// Ramps linearly from ``0.0`` to ``1.0`` over each unit interval:
// ``x - floor(x)``.
// 
// Args:
// x: Input phase (period 1)
// 
// Returns:
// Sawtooth wave value in ``[0, 1)``
//
float wave_sawtooth(float x)
{
	return x - floor(x);
}

// Periodic unit-period square wave in {0, 1} with configurable duty cycle.
// 
// Returns ``1.0`` when ``x - floor(x) < duty`` and ``0.0`` otherwise,
// evaluated branchlessly as ``1.0 - step(duty, x - floor(x))``.
// 
// Args:
// x: Input phase (period 1)
// duty: High-state fraction per period in ``[0, 1]`` (default ``0.5``)
// 
// Returns:
// Square wave value (``1.0`` or ``0.0``)
//
float wave_square(float x, float duty)
{
	float t = x - floor(x);
	return 1.0 - step(duty, t);
}

float eval_all_shaping(float x)
{
	float total = linear_step(0.2, 0.8, x);
	total += smoothstep_quintic(0.0, 1.0, x);
	total += remap(x, 0.0, 1.0, -1.0, 1.0);
	total += remap_unclamped(x, 0.0, 1.0, -1.0, 1.0);
	total += bias(x, 0.7);
	total += gain(x, 0.8);
	total += pulse(0.25, 0.75, x);
	total += smooth_pulse(0.1, 0.3, 0.7, 0.9, x);
	total += wave_triangle(x);
	total += wave_sawtooth(x);
	total += wave_square(x, 0.5);
	return total;
}

void main()
{
}

