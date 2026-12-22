"""Colour difference for matching threads: sRGB to CIELAB, and the CIEDE2000 difference (amendment 15).

Headless and standard library only. Colours are ``#rrggbb`` sRGB strings, as everywhere in stitchroute. CIELAB
uses the D65 white of sRGB; CIEDE2000 follows Sharma, Wu and Dalal, "The CIEDE2000 color-difference formula:
implementation notes, supplementary test data, and mathematical observations" (2005), with kL = kC = kH = 1.

:func:`parse_colour` reads a colour typed by hand: ``#bd1136`` (or ``#b13``), ``rgb(189, 17, 54)`` or just
``189 17 54``, and ``hsv(345, 91%, 74%)`` or ``hsv 345 91 74`` (hue in degrees, saturation and value in percent).
"""

from __future__ import annotations

import colorsys
import math
import re
from functools import cache

#: sRGB (linear) to CIE XYZ, D65, as IEC 61966-2-1 gives it to seven places.
_TO_XYZ = (
    (0.4124564, 0.3575761, 0.1804375),
    (0.2126729, 0.7151522, 0.0721750),
    (0.0193339, 0.1191920, 0.9503041),
)
#: The reference white: sRGB white itself, so that grey has a = b = 0.
_WHITE = tuple(sum(row) for row in _TO_XYZ)
_HEX = re.compile(r"#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})")
_NUMBER = r"(\d+(?:\.\d*)?|\.\d+)"
_TRIPLE = re.compile(rf"\(?\s*{_NUMBER}\s*[°]?\s*[,;\s]\s*{_NUMBER}\s*%?\s*[,;\s]\s*{_NUMBER}\s*%?\s*\)?")


def _linear(channel: int) -> float:
    c = channel / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _f(t: float) -> float:
    delta = 6 / 29
    return t ** (1 / 3) if t > delta**3 else t / (3 * delta**2) + 4 / 29


@cache
def rgb_to_lab(rgb: str) -> tuple[float, float, float]:
    """CIELAB ``(L, a, b)`` of an sRGB colour ``#rrggbb``, D65."""
    r, g, b = (_linear(int(rgb[i:i + 2], 16)) for i in (1, 3, 5))
    x, y, z = (row[0] * r + row[1] * g + row[2] * b for row in _TO_XYZ)
    fx, fy, fz = (_f(v / w) for v, w in zip((x, y, z), _WHITE))
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def ciede2000(lab1: tuple[float, float, float], lab2: tuple[float, float, float]) -> float:
    """The CIEDE2000 colour difference between two CIELAB colours (kL = kC = kH = 1)."""
    l1, a1, b1 = lab1
    l2, a2, b2 = lab2
    c_bar = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = 0.5 * (1 - math.sqrt(c_bar**7 / (c_bar**7 + 25**7)))
    a1p, a2p = (1 + g) * a1, (1 + g) * a2
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360 if (a1p or b1) else 0.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360 if (a2p or b2) else 0.0

    dl = l2 - l1
    dc = c2p - c1p
    if c1p * c2p == 0:
        dh = 0.0
    elif abs(h2p - h1p) <= 180:
        dh = h2p - h1p
    elif h2p - h1p > 180:
        dh = h2p - h1p - 360
    else:
        dh = h2p - h1p + 360
    d_hue = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh) / 2)

    l_bar = (l1 + l2) / 2
    cp_bar = (c1p + c2p) / 2
    if c1p * c2p == 0:
        h_bar = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        h_bar = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        h_bar = (h1p + h2p + 360) / 2
    else:
        h_bar = (h1p + h2p - 360) / 2
    t = (1 - 0.17 * math.cos(math.radians(h_bar - 30)) + 0.24 * math.cos(math.radians(2 * h_bar))
         + 0.32 * math.cos(math.radians(3 * h_bar + 6)) - 0.20 * math.cos(math.radians(4 * h_bar - 63)))
    d_theta = 30 * math.exp(-(((h_bar - 275) / 25) ** 2))
    r_c = 2 * math.sqrt(cp_bar**7 / (cp_bar**7 + 25**7))
    s_l = 1 + 0.015 * (l_bar - 50) ** 2 / math.sqrt(20 + (l_bar - 50) ** 2)
    s_c = 1 + 0.045 * cp_bar
    s_h = 1 + 0.015 * cp_bar * t
    r_t = -math.sin(math.radians(2 * d_theta)) * r_c
    return math.sqrt((dl / s_l) ** 2 + (dc / s_c) ** 2 + (d_hue / s_h) ** 2 + r_t * (dc / s_c) * (d_hue / s_h))


def difference(rgb1: str, rgb2: str) -> float:
    """The CIEDE2000 difference between two sRGB colours ``#rrggbb``."""
    return ciede2000(rgb_to_lab(rgb1.lower()), rgb_to_lab(rgb2.lower()))


def parse_colour(text: str) -> str | None:
    """The ``#rrggbb`` colour a typed text gives, or ``None`` if it does not read as one.

    ``#bd1136``, ``#b13``, ``rgb(189, 17, 54)``, ``189 17 54`` and ``189,17,54`` are RGB (0-255 each); ``hsv(345,
    91%, 74%)`` and ``hsv 345 91 74`` are hue in degrees (0-360) with saturation and value in percent (0-100). A
    bare number, or numbers out of range, is not a colour."""
    text = text.strip().lower()
    if text.startswith("#"):
        match = _HEX.fullmatch(text)
        if not match:
            return None
        digits = match.group(1)
        if len(digits) == 3:
            digits = "".join(d * 2 for d in digits)
        return f"#{digits}"
    model = "rgb"
    for prefix in ("rgb", "hsv"):
        if text.startswith(prefix):
            model, text = prefix, text[len(prefix):]
            break
    match = _TRIPLE.fullmatch(text.strip())
    if not match:
        return None
    first, second, third = (float(v) for v in match.groups())
    if model == "rgb" and ("%" in text or "°" in text):
        return None  # RGB channels are 0-255, not percent or degrees
    if model == "rgb":
        if max(first, second, third) > 255 or any(v != int(v) for v in (first, second, third)):
            return None
        channels = (first, second, third)
    else:
        if first > 360 or second > 100 or third > 100:
            return None
        channels = tuple(255 * c for c in colorsys.hsv_to_rgb((first % 360) / 360, second / 100, third / 100))
    return "#" + "".join(f"{round(c):02x}" for c in channels)


__all__ = ["ciede2000", "difference", "parse_colour", "rgb_to_lab"]
