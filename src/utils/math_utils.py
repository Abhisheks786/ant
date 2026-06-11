"""
utils/math_utils.py — Common math helpers used across the codebase.
"""

from __future__ import annotations
import math


def lerp(a: float, b: float, t: float) -> float:
    """Linear interpolation between a and b by factor t (clamped 0..1)."""
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    """Smooth Hermite interpolation. Returns 0..1."""
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def approach(current: float, target: float, step: float) -> float:
    """Move current toward target by at most step, without overshoot."""
    if current < target:
        return min(current + step, target)
    return max(current - step, target)


def angle_between(
    ax: float, ay: float, bx: float, by: float
) -> float:
    """Angle in radians from point A to point B."""
    return math.atan2(by - ay, bx - ax)


def dist_sq(ax: float, ay: float, bx: float, by: float) -> float:
    dx = bx - ax
    dy = by - ay
    return dx * dx + dy * dy


def dist(ax: float, ay: float, bx: float, by: float) -> float:
    return math.hypot(bx - ax, by - ay)


def normalise(vx: float, vy: float) -> tuple[float, float]:
    """Return the unit vector of (vx, vy); returns (0,0) if zero-length."""
    length = math.hypot(vx, vy)
    if length < 1e-9:
        return (0.0, 0.0)
    return (vx / length, vy / length)


def wrap_angle(a: float) -> float:
    """Wrap angle to [-π, π]."""
    while a > math.pi:
        a -= math.tau
    while a < -math.pi:
        a += math.tau
    return a
