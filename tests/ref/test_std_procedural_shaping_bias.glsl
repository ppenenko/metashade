#version 450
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

void main()
{
}

