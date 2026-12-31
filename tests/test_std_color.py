# Copyright 2026 Pavlo Penenko
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tests for metashade.std.color (spaces, grading, spectral)."""

import math
import pytest

from metashade.util.testing import ctx_cls_hgo
from metashade.std.color import spaces, grading, spectral


# ---------------------------------------------------------------------------
# Minimal numerical evaluator for executing Metashade @export functions in
# pure Python so numerical tests exercise the exact shader implementations.
# ---------------------------------------------------------------------------

class _NumFloat:
    def __init__(self, val, sh):
        self.v = float(val)
        self._sh = sh

    def _val(self, other):
        return other.v if isinstance(other, _NumFloat) else float(other)

    def __add__(self, other):
        return _NumFloat(self.v + self._val(other), self._sh)

    def __sub__(self, other):
        return _NumFloat(self.v - self._val(other), self._sh)

    def __mul__(self, other):
        return _NumFloat(self.v * self._val(other), self._sh)

    def __truediv__(self, other):
        d = self._val(other)
        if d == 0.0 and not self._sh._is_active():
            return _NumFloat(0.0, self._sh)
        return _NumFloat(self.v / d, self._sh)

    def __neg__(self):
        return _NumFloat(-self.v, self._sh)

    def __lt__(self, other):
        return self.v < self._val(other)

    def __le__(self, other):
        return self.v <= self._val(other)

    def __gt__(self, other):
        return self.v > self._val(other)

    def __ge__(self, other):
        return self.v >= self._val(other)

    def __eq__(self, other):
        return self.v == self._val(other)

    def abs(self):
        return _NumFloat(abs(self.v), self._sh)

    def floor(self):
        return _NumFloat(math.floor(self.v), self._sh)

    def exp(self):
        return _NumFloat(math.exp(self.v), self._sh)

    def min(self, other):
        return _NumFloat(min(self.v, self._val(other)), self._sh)

    def max(self, other):
        return _NumFloat(max(self.v, self._val(other)), self._sh)

    def clamp(self, lo, hi):
        return _NumFloat(
            max(self._val(lo), min(self._val(hi), self.v)), self._sh
        )

    def saturate(self):
        return self.clamp(0.0, 1.0)

    def pow(self, exp):
        return _NumFloat(self.v ** self._val(exp), self._sh)

    def lerp(self, a, b):
        if isinstance(a, _NumVec3):
            return a.__class__(
                (
                    a._c[i] + (b._c[i] - a._c[i]) * self.v
                    for i in range(3)
                ),
                self._sh,
            )
        av, bv = self._val(a), self._val(b)
        return _NumFloat(av + (bv - av) * self.v, self._sh)


class _NumVec3:
    def __init__(self, val, sh):
        if isinstance(val, _NumVec3):
            self._c = tuple(val._c)
        elif isinstance(val, (_NumFloat, int, float)):
            f = val.v if isinstance(val, _NumFloat) else float(val)
            self._c = (f, f, f)
        else:
            self._c = tuple(
                c.v if isinstance(c, _NumFloat) else float(c) for c in val
            )
        self._sh = sh

    @property
    def x(self):
        return _NumFloat(self._c[0], self._sh)

    @property
    def y(self):
        return _NumFloat(self._c[1], self._sh)

    @property
    def z(self):
        return _NumFloat(self._c[2], self._sh)

    @property
    def r(self):
        return self.x

    @property
    def g(self):
        return self.y

    @property
    def b(self):
        return self.z

    def __add__(self, other):
        return self.__class__(
            (self._c[i] + other._c[i] for i in range(3)), self._sh
        )

    def __sub__(self, other):
        return self.__class__(
            (self._c[i] - other._c[i] for i in range(3)), self._sh
        )

    def __mul__(self, other):
        if isinstance(other, _NumVec3):
            return self.__class__(
                (self._c[i] * other._c[i] for i in range(3)), self._sh
            )
        s = other.v if isinstance(other, _NumFloat) else float(other)
        return self.__class__((c * s for c in self._c), self._sh)

    def __truediv__(self, other):
        if isinstance(other, _NumVec3):
            return self.__class__(
                (self._c[i] / other._c[i] for i in range(3)), self._sh
            )
        s = other.v if isinstance(other, _NumFloat) else float(other)
        return self.__class__((c / s for c in self._c), self._sh)

    def max(self, other):
        if isinstance(other, _NumVec3):
            return self.__class__(
                (max(self._c[i], other._c[i]) for i in range(3)), self._sh
            )
        s = other.v if isinstance(other, _NumFloat) else float(other)
        return self.__class__((max(c, s) for c in self._c), self._sh)

    def min(self, other):
        if isinstance(other, _NumVec3):
            return self.__class__(
                (min(self._c[i], other._c[i]) for i in range(3)), self._sh
            )
        s = other.v if isinstance(other, _NumFloat) else float(other)
        return self.__class__((min(c, s) for c in self._c), self._sh)

    def pow(self, exp):
        return self.__class__(
            (self._c[i] ** exp._c[i] for i in range(3)), self._sh
        )

    def saturate(self):
        return self.__class__(
            (max(0.0, min(1.0, c)) for c in self._c), self._sh
        )

    def lerp(self, a, b):
        return a.__class__(
            (
                a._c[i] + (b._c[i] - a._c[i]) * self._c[i]
                for i in range(3)
            ),
            self._sh,
        )


class _NumRgbF(_NumVec3):
    pass


class _BranchCtx:
    def __init__(self, sh, cond):
        self._sh = sh
        self._cond = bool(cond)

    def __enter__(self):
        depth = len(self._sh._cond_stack)
        self._sh._last_cond[depth] = self._cond
        self._sh._cond_stack.append(self._cond)

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._sh._cond_stack.pop()
        return False


class _EarlyReturn(Exception):
    def __init__(self, value):
        self.value = value


class _NumSh:
    """Minimal numeric evaluator for Metashade functions."""

    def __init__(self):
        object.__setattr__(self, '_locals', {})
        object.__setattr__(self, '_cond_stack', [])
        object.__setattr__(self, '_last_cond', {})

    def _is_active(self):
        return all(self._cond_stack)

    def Float(self, val):
        return _NumFloat(val, self)

    def Float3(self, val):
        return _NumVec3(val, self)

    def RgbF(self, val):
        return _NumRgbF(val, self)

    def if_(self, cond):
        return _BranchCtx(self, cond)

    def else_(self):
        depth = len(self._cond_stack)
        return _BranchCtx(self, not self._last_cond[depth])

    def return_(self, val):
        if self._is_active():
            raise _EarlyReturn(val)

    def __setattr__(self, name, value):
        if self._is_active():
            if isinstance(value, (int, float)):
                value = _NumFloat(value, self)
            self._locals[name] = value

    def __getattr__(self, name):
        if name in self._locals:
            return self._locals[name]
        if not self._is_active():
            return _NumFloat(0.0, self)
        raise AttributeError(name)


def _eval(fn, **kwargs):
    sh = _NumSh()
    wrapped = {}
    for k, v in kwargs.items():
        if isinstance(v, (tuple, list)):
            wrapped[k] = (
                sh.RgbF(v)
                if k in ('rgb', 'shadows', 'midtones', 'highlights')
                else sh.Float3(v)
            )
        else:
            wrapped[k] = sh.Float(v)
    try:
        fn(sh, **wrapped)
    except _EarlyReturn as ret:
        res = ret.value
    else:
        raise AssertionError(f'{fn.__name__} did not return a value')
    if isinstance(res, _NumFloat):
        return res.v
    return res._c


# ---------------------------------------------------------------------------
# Cross-target code generation & compilation tests (HLSL, GLSL, OSL)
# ---------------------------------------------------------------------------

class TestStdColorCodegen:
    @ctx_cls_hgo
    def test_std_color_spaces(self, ctx_cls):
        """Instantiate all color space conversion functions across targets."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(spaces)

    @ctx_cls_hgo
    def test_std_color_grading(self, ctx_cls):
        """Instantiate all color grading functions across targets."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(grading)

    @ctx_cls_hgo
    def test_std_color_spectral(self, ctx_cls):
        """Instantiate all spectral color functions across targets."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(spectral)

    @ctx_cls_hgo
    def test_std_color_calls_and_defaults(self, ctx_cls):
        """Verify calling every color function (including default args) compiles."""
        ctx = ctx_cls(dummy_entry_point=True)
        with ctx as sh:
            sh.instantiate(spaces)
            sh.instantiate(grading)
            sh.instantiate(spectral)

            with sh.function('color_pipeline', sh.RgbF)(
                rgb=sh.RgbF, temp_k=sh.Float, wave_nm=sh.Float
            ):
                sh.lum = sh.luminance(rgb=sh.rgb)
                sh.hsv = sh.rgb_to_hsv(rgb=sh.rgb)
                sh.c1 = sh.hsv_to_rgb(hsv=sh.hsv)
                sh.hsl = sh.rgb_to_hsl(rgb=sh.c1)
                sh.c2 = sh.hsl_to_rgb(hsl=sh.hsl)
                sh.c3 = sh.lift_gamma_gain(rgb=sh.c2)
                sh.c4 = sh.tri_tone(rgb=sh.c3)
                sh.bb = sh.blackbody(temperature_k=sh.temp_k)
                sh.wl = sh.wavelength_to_rgb(wavelength_nm=sh.wave_nm)
                sh.return_((sh.c4 + sh.bb + sh.wl) * sh.lum)


# ---------------------------------------------------------------------------
# Numerical accuracy tests
# ---------------------------------------------------------------------------

class TestColorSpacesNumerical:
    @pytest.mark.parametrize('rgb, expected', [
        ((0.0, 0.0, 0.0), 0.0),
        ((1.0, 1.0, 1.0), 1.0),
        ((1.0, 0.0, 0.0), 0.2126),
        ((0.0, 1.0, 0.0), 0.7152),
        ((0.0, 0.0, 1.0), 0.0722),
        ((0.5, 0.5, 0.5), 0.5),
    ])
    def test_luminance(self, rgb, expected):
        assert _eval(spaces.luminance, rgb=rgb) == pytest.approx(expected, abs=1e-6)

    @pytest.mark.parametrize('rgb, expected_hsv', [
        ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        ((1.0, 1.0, 1.0), (0.0, 0.0, 1.0)),
        ((0.5, 0.5, 0.5), (0.0, 0.0, 0.5)),
        ((1.0, 0.0, 0.0), (0.0, 1.0, 1.0)),
        ((1.0, 1.0, 0.0), (1.0 / 6.0, 1.0, 1.0)),
        ((0.0, 1.0, 0.0), (2.0 / 6.0, 1.0, 1.0)),
        ((0.0, 1.0, 1.0), (3.0 / 6.0, 1.0, 1.0)),
        ((0.0, 0.0, 1.0), (4.0 / 6.0, 1.0, 1.0)),
        ((1.0, 0.0, 1.0), (5.0 / 6.0, 1.0, 1.0)),
        ((0.5, 0.25, 0.25), (0.0, 0.5, 0.5)),
    ])
    def test_rgb_hsv_known_values(self, rgb, expected_hsv):
        hsv = _eval(spaces.rgb_to_hsv, rgb=rgb)
        assert hsv == pytest.approx(expected_hsv, abs=1e-6)
        back = _eval(spaces.hsv_to_rgb, hsv=hsv)
        assert back == pytest.approx(rgb, abs=1e-6)

    def test_rgb_hsv_roundtrip_grid(self):
        samples = [0.0, 0.15, 0.37, 0.5, 0.73, 1.0]
        for r in samples:
            for g in samples:
                for b in samples:
                    hsv = _eval(spaces.rgb_to_hsv, rgb=(r, g, b))
                    assert 0.0 <= hsv[0] < 1.0
                    assert 0.0 <= hsv[1] <= 1.0 + 1e-7
                    back = _eval(spaces.hsv_to_rgb, hsv=hsv)
                    assert back == pytest.approx((r, g, b), abs=1e-6)

    def test_hsv_hue_wrapping(self):
        base = _eval(spaces.hsv_to_rgb, hsv=(0.25, 0.8, 0.6))
        assert _eval(spaces.hsv_to_rgb, hsv=(1.25, 0.8, 0.6)) == pytest.approx(base, abs=1e-6)
        assert _eval(spaces.hsv_to_rgb, hsv=(-0.75, 0.8, 0.6)) == pytest.approx(base, abs=1e-6)

    @pytest.mark.parametrize('rgb, expected_hsl', [
        ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        ((1.0, 1.0, 1.0), (0.0, 0.0, 1.0)),
        ((0.5, 0.5, 0.5), (0.0, 0.0, 0.5)),
        ((1.0, 0.0, 0.0), (0.0, 1.0, 0.5)),
        ((1.0, 1.0, 0.0), (1.0 / 6.0, 1.0, 0.5)),
        ((0.0, 1.0, 0.0), (2.0 / 6.0, 1.0, 0.5)),
        ((0.0, 1.0, 1.0), (3.0 / 6.0, 1.0, 0.5)),
        ((0.0, 0.0, 1.0), (4.0 / 6.0, 1.0, 0.5)),
        ((1.0, 0.0, 1.0), (5.0 / 6.0, 1.0, 0.5)),
        ((0.625, 0.625, 0.875), (4.0 / 6.0, 0.5, 0.75)),
    ])
    def test_rgb_hsl_known_values(self, rgb, expected_hsl):
        hsl = _eval(spaces.rgb_to_hsl, rgb=rgb)
        assert hsl == pytest.approx(expected_hsl, abs=1e-6)
        back = _eval(spaces.hsl_to_rgb, hsl=hsl)
        assert back == pytest.approx(rgb, abs=1e-6)

    def test_rgb_hsl_roundtrip_grid(self):
        samples = [0.0, 0.15, 0.37, 0.5, 0.73, 1.0]
        for r in samples:
            for g in samples:
                for b in samples:
                    hsl = _eval(spaces.rgb_to_hsl, rgb=(r, g, b))
                    assert 0.0 <= hsl[0] < 1.0
                    assert 0.0 <= hsl[1] <= 1.0 + 1e-7
                    assert 0.0 <= hsl[2] <= 1.0 + 1e-7
                    back = _eval(spaces.hsl_to_rgb, hsl=hsl)
                    assert back == pytest.approx((r, g, b), abs=1e-6)

    def test_hsl_hue_wrapping(self):
        base = _eval(spaces.hsl_to_rgb, hsl=(0.35, 0.7, 0.45))
        assert _eval(spaces.hsl_to_rgb, hsl=(2.35, 0.7, 0.45)) == pytest.approx(base, abs=1e-6)
        assert _eval(spaces.hsl_to_rgb, hsl=(-0.65, 0.7, 0.45)) == pytest.approx(base, abs=1e-6)


class TestColorGradingNumerical:
    def test_lift_gamma_gain_identity(self):
        rgb = (0.2, 0.5, 0.8)
        assert _eval(grading.lift_gamma_gain, rgb=rgb, lift=0.0, gamma=1.0, gain=1.0) == pytest.approx(rgb, abs=1e-6)

    def test_lift_gamma_gain_values(self):
        rgb = (0.25, 0.5, 1.0)
        out = _eval(grading.lift_gamma_gain, rgb=rgb, lift=0.1, gamma=2.0, gain=1.5)
        expected = tuple(0.1 + (c ** 2.0) * 1.5 for c in rgb)
        assert out == pytest.approx(expected, abs=1e-6)

    def test_lift_gamma_gain_clamps_negative_input(self):
        out = _eval(grading.lift_gamma_gain, rgb=(-0.5, 0.25, 0.0), lift=0.05, gamma=2.2, gain=1.0)
        assert out == pytest.approx((0.05, 0.05 + 0.25 ** 2.2, 0.05), abs=1e-6)

    def test_tri_tone_anchor_points(self):
        shadows = (0.05, 0.02, 0.1)
        midtones = (0.3, 0.12, 0.06)
        highlights = (1.0, 0.95, 0.85)
        mid = 0.2

        assert _eval(
            grading.tri_tone, rgb=(0.0, 0.0, 0.0),
            shadows=shadows, midtones=midtones, highlights=highlights, midtone_lum=mid
        ) == pytest.approx(shadows, abs=1e-6)

        assert _eval(
            grading.tri_tone, rgb=(mid, mid, mid),
            shadows=shadows, midtones=midtones, highlights=highlights, midtone_lum=mid
        ) == pytest.approx(midtones, abs=1e-6)

        assert _eval(
            grading.tri_tone, rgb=(1.0, 1.0, 1.0),
            shadows=shadows, midtones=midtones, highlights=highlights, midtone_lum=mid
        ) == pytest.approx(highlights, abs=1e-6)

    def test_tri_tone_interpolation_and_clamping(self):
        shadows = (0.0, 0.0, 0.0)
        midtones = (0.4, 0.2, 0.1)
        highlights = (1.0, 1.0, 1.0)
        mid = 0.2

        # Channel 0 at midpoint below (0.1 -> halfway shadows..midtones)
        # Channel 1 at midpoint above (0.6 -> halfway midtones..highlights)
        # Channel 2 beyond [0, 1] (1.5 -> clamped to highlights)
        out = _eval(
            grading.tri_tone, rgb=(0.1, 0.6, 1.5),
            shadows=shadows, midtones=midtones, highlights=highlights, midtone_lum=mid
        )
        assert out == pytest.approx((0.2, 0.6, 1.0), abs=1e-6)


class TestSpectralNumerical:
    def test_blackbody_6500k_near_white(self):
        c = _eval(spectral.blackbody, temperature_k=6500.0)
        assert max(c) == pytest.approx(1.0, abs=1e-6)
        assert all(ch > 0.93 for ch in c)

    def test_blackbody_warm_and_cool(self):
        warm_1000 = _eval(spectral.blackbody, temperature_k=1000.0)
        assert warm_1000[0] == pytest.approx(1.0, abs=1e-6)
        assert warm_1000[1] < 0.05
        assert warm_1000[2] == pytest.approx(0.0, abs=1e-6)

        warm_2700 = _eval(spectral.blackbody, temperature_k=2700.0)
        assert warm_2700[0] == pytest.approx(1.0, abs=1e-6)
        assert warm_2700[0] > warm_2700[1] > warm_2700[2] > 0.0

        cool_15000 = _eval(spectral.blackbody, temperature_k=15000.0)
        assert cool_15000[2] == pytest.approx(1.0, abs=1e-6)
        assert cool_15000[2] > cool_15000[1] > cool_15000[0] > 0.0

        cool_40000 = _eval(spectral.blackbody, temperature_k=40000.0)
        assert cool_40000[2] == pytest.approx(1.0, abs=1e-6)
        assert cool_40000[2] > cool_40000[1] > cool_40000[0] > 0.0

    def test_blackbody_monotonic_and_clamped(self):
        # Blue-to-red ratio increases monotonically with temperature
        temps = [1500.0, 2500.0, 4000.0, 6500.0, 10000.0, 20000.0, 40000.0]
        ratios = []
        for t in temps:
            r, g, b = _eval(spectral.blackbody, temperature_k=t)
            assert 0.0 <= r <= 1.0 and 0.0 <= g <= 1.0 and 0.0 <= b <= 1.0
            ratios.append(b / r)
        for i in range(len(ratios) - 1):
            assert ratios[i] < ratios[i + 1]

        # Out-of-range temperatures clamp cleanly to [1000, 40000]
        assert _eval(spectral.blackbody, temperature_k=100.0) == pytest.approx(
            _eval(spectral.blackbody, temperature_k=1000.0), abs=1e-6
        )
        assert _eval(spectral.blackbody, temperature_k=100000.0) == pytest.approx(
            _eval(spectral.blackbody, temperature_k=40000.0), abs=1e-6
        )

    def test_blackbody_matches_planck_integration(self):
        # Compare Krystek analytic approximation against direct Planck's Law
        # integration with the CIE 1931 color matching functions.
        c2 = 1.438776877e7  # nm * K
        for temp in [1500.0, 2700.0, 4000.0, 6500.0, 10000.0, 20000.0, 40000.0]:
            rx = ry = rz = 0.0
            for w in range(380, 781, 4):
                x_exp = c2 / (w * temp)
                rad = 0.0 if x_exp > 700.0 else (w ** -5) / (math.exp(x_exp) - 1.0)
                t1 = (w - 442.0) * (0.0624 if w < 442.0 else 0.0374)
                t2 = (w - 599.8) * (0.0264 if w < 599.8 else 0.0323)
                t3 = (w - 501.1) * (0.0490 if w < 501.1 else 0.0382)
                cx = 0.362 * math.exp(-0.5 * t1 * t1) + 1.056 * math.exp(-0.5 * t2 * t2) - 0.065 * math.exp(-0.5 * t3 * t3)
                t1 = (w - 568.8) * (0.0213 if w < 568.8 else 0.0247)
                t2 = (w - 530.9) * (0.0613 if w < 530.9 else 0.0322)
                cy = 0.821 * math.exp(-0.5 * t1 * t1) + 0.286 * math.exp(-0.5 * t2 * t2)
                t1 = (w - 437.0) * (0.0845 if w < 437.0 else 0.0278)
                t2 = (w - 459.0) * (0.0385 if w < 459.0 else 0.0725)
                cz = 1.217 * math.exp(-0.5 * t1 * t1) + 0.681 * math.exp(-0.5 * t2 * t2)
                rx += rad * cx
                ry += rad * cy
                rz += rad * cz
            r = max(0.0, 3.2404542 * rx - 1.5371385 * ry - 0.4985314 * rz)
            g = max(0.0, -0.9692660 * rx + 1.8760108 * ry + 0.0415560 * rz)
            b = max(0.0, 0.0556434 * rx - 0.2040259 * ry + 1.0572252 * rz)
            m = max(r, g, b)
            expected = (r / m, g / m, b / m)
            actual = _eval(spectral.blackbody, temperature_k=temp)
            assert actual == pytest.approx(expected, abs=0.02)

    def test_wavelength_to_rgb_spectral_primaries(self):
        # 450 nm: dominant blue
        blue = _eval(spectral.wavelength_to_rgb, wavelength_nm=450.0)
        assert blue[2] > 1.5
        assert blue[2] > blue[0]
        assert blue[1] == 0.0

        # 550 nm: pure green
        green = _eval(spectral.wavelength_to_rgb, wavelength_nm=550.0)
        assert green[1] > 1.0
        assert green[0] == 0.0
        assert green[2] == 0.0

        # 650 nm: pure red
        red = _eval(spectral.wavelength_to_rgb, wavelength_nm=650.0)
        assert red[0] > 0.5
        assert red[1] == 0.0
        assert red[2] == 0.0

        # 580 nm: yellow-orange (red + green, no blue)
        yellow = _eval(spectral.wavelength_to_rgb, wavelength_nm=580.0)
        assert yellow[0] > 1.0 and yellow[1] > 0.5 and yellow[2] == 0.0

        # 500 nm: cyan-green (green + blue, no red)
        cyan = _eval(spectral.wavelength_to_rgb, wavelength_nm=500.0)
        assert cyan[0] == 0.0 and cyan[1] > 0.5 and cyan[2] > 0.1

    def test_wavelength_to_rgb_bounds_and_non_negative(self):
        for w in [0.0, 200.0, 379.9, 780.1, 1000.0]:
            assert _eval(spectral.wavelength_to_rgb, wavelength_nm=w) == (0.0, 0.0, 0.0)

        for w in range(380, 781, 5):
            r, g, b = _eval(spectral.wavelength_to_rgb, wavelength_nm=float(w))
            assert r >= 0.0 and g >= 0.0 and b >= 0.0
