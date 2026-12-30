#version 450
struct Inner
{
	float x;
	float y;
};

struct Outer
{
	Inner inner;
	float scale;
};

struct PlainOuter
{
	Inner inner;
	float scale;
};

Outer testNested()
{
	// All-defaulted nested struct
	Outer o1 = Outer(Inner(1.0, 2.0), 3.0);
	// Override inner with partially-overridden Inner
	Outer o2 = Outer(Inner(5.0, 2.0), 3.0);
	// Override outer scalar only
	Outer o3 = Outer(Inner(1.0, 2.0), 4.0);
	// Plain outer struct without defaults stays uninitialized
	PlainOuter plain;
	Inner i = Inner(1.0, 9.0);
	plain.inner = i;
	plain.scale = 2.0;
	o1.inner.x = (o2.inner.x + o3.scale) + plain.inner.y;
	return o1;
}

void main()
{
}

