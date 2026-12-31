#version 450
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

void main()
{
}

