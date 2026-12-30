"""Deterministic Math Kernel powered by SymPy & NumPy.

Converts validated MathDSL into a mathematically exact 3D SceneGraph
using Three.js coordinate convention (Y is UP, base lies on XZ plane y = 0).
"""

from __future__ import annotations

import math
from typing import Any
import numpy as np
import sympy as sp

from app.safe_expr import parse_function_expr, parse_scalar_expr
from app.schemas import (
    Angle3D,
    BaseSpec,
    BoundingBox3D,
    Calculus3DDSL,
    CalculusCurveData,
    CalculusCurvePoint,
    CalculusData,
    CalculusSliceData,
    ConstraintCentroid,
    ConstraintCone,
    ConstraintCylinder,
    ConstraintFootOfPerpendicular,
    ConstraintMidpoint,
    ConstraintPerpToPlane,
    ConstraintRatioPoint,
    ConstraintRegularPyramid,
    ConstraintSectionPlane,
    ConstraintSphere,
    ConstraintVerticalPrism,
    Face3D,
    GeometryConstraint,
    MetricItem,
    OxyzDSL,
    Point3D,
    PrimitiveSolid3D,
    ResolvedStep,
    SceneGraph,
    Segment3D,
    SolidGeometryDSL,
    SolutionStepDSL,
)


Vec3 = np.ndarray


class MathKernelError(ValueError):
    """Raised when DSL constraints are mathematically invalid or unsolvable."""


_RADICAL_BASIS = [
    sp.pi,
    sp.sqrt(2),
    sp.sqrt(3),
    sp.sqrt(5),
    sp.sqrt(6),
    sp.sqrt(7),
]


def _fmt_exact_latex(val: float | sp.Expr, prefix: str = "") -> tuple[str, str]:
    """Return (plain_text, latex) keeping exact radicals (√2, √3, √5...) and π whenever possible."""
    try:
        if isinstance(val, (int, float)):
            # Try exact nsimplify against common THPT radicals & pi
            cand = sp.nsimplify(val, _RADICAL_BASIS, tolerance=1e-4)
            # Reject overly messy high-digit fractions
            s_cand = str(cand)
            if len(s_cand) <= 28 and not cand.has(sp.Float):
                expr = cand
            else:
                expr = sp.Rational(round(val, 4)).limit_denominator(1000)
        else:
            expr = sp.simplify(val)
        tex = sp.latex(expr)
        plain = (
            str(expr)
            .replace("sqrt(", "√(")
            .replace("pi", "π")
            .replace("*", "·")
        )
        # Clean simple √(2) -> √2
        import re as _re
        plain = _re.sub(r"√\((\d+)\)", r"√\1", plain)
        full_tex = f"{prefix}{tex}" if prefix else tex
        return plain, full_tex
    except Exception:
        fval = float(val) if isinstance(val, (int, float)) else float(val.evalf())
        s = f"{fval:g}"
        return s, f"{prefix}{s}" if prefix else s


def _to_float(val: str | int | float | None, params: dict[str, float], default: float) -> float:
    if val is None:
        return default
    expr = parse_scalar_expr(val, params)
    num = complex(expr.evalf())
    if abs(num.imag) > 1e-6:
        raise MathKernelError(f"Expression '{val}' produced complex value: {num}")
    return float(num.real)


def _v3(x: float, y: float, z: float) -> Vec3:
    return np.array([float(x), float(y), float(z)], dtype=np.float64)


def _tup(v: Vec3) -> tuple[float, float, float]:
    return (round(float(v[0]), 5), round(float(v[1]), 5), round(float(v[2]), 5))


def _dist(a: Vec3, b: Vec3) -> float:
    return float(np.linalg.norm(b - a))


def _angle_deg(p1: Vec3, vertex: Vec3, p2: Vec3) -> float:
    u = p1 - vertex
    v = p2 - vertex
    nu = float(np.linalg.norm(u))
    nv = float(np.linalg.norm(v))
    if nu < 1e-9 or nv < 1e-9:
        return 0.0
    cos_t = max(-1.0, min(1.0, float(np.dot(u, v) / (nu * nv))))
    return round(math.degrees(math.acos(cos_t)), 2)


def _compute_bbox(positions: list[tuple[float, float, float]]) -> BoundingBox3D:
    if not positions:
        return BoundingBox3D(
            min=(-2.0, -2.0, -2.0),
            max=(2.0, 2.0, 2.0),
            center=(0.0, 0.0, 0.0),
            radius=3.5,
        )
    arr = np.array(positions, dtype=np.float64)
    mn = arr.min(axis=0)
    mx = arr.max(axis=0)
    center = (mn + mx) / 2.0
    radius = float(np.linalg.norm(mx - mn) / 2.0)
    return BoundingBox3D(
        min=_tup(mn),
        max=_tup(mx),
        center=_tup(center),
        radius=max(radius, 1.5),
    )


def _camera_for_bbox(bbox: BoundingBox3D, elev: float = 0.62, azim: float = 0.82) -> tuple[float, float, float]:
    d = max(bbox.radius * 3.65, 6.8)
    cx, cy, cz = bbox.center
    return (
        round(cx + d * math.cos(elev) * math.cos(azim), 3),
        round(cy + d * math.sin(elev), 3),
        round(cz + d * math.cos(elev) * math.sin(azim), 3),
    )


def _plane_normal(pts: list[Vec3]) -> Vec3:
    if len(pts) < 3:
        return _v3(0.0, 1.0, 0.0)
    n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
    norm = float(np.linalg.norm(n))
    if norm < 1e-9:
        return _v3(0.0, 1.0, 0.0)
    n = n / norm
    # Prefer upward normal for horizontal-ish planes
    if n[1] < 0 and abs(n[1]) > 0.2:
        n = -n
    return n


def _polygon_area_xz(pts: list[Vec3]) -> float:
    n = len(pts)
    if n < 3:
        return 0.0
    area = 0.0
    for i in range(n):
        j = (i + 1) % n
        area += pts[i][0] * pts[j][2] - pts[j][0] * pts[i][2]
    return abs(area) * 0.5


def _build_base_vertices(base: BaseSpec, params: dict[str, float]) -> dict[str, Vec3]:
    """Generate canonical, well-proportioned base polygon on XZ plane (y = 0)."""
    a = _to_float(base.side, params, 2.0)
    if a <= 0:
        raise MathKernelError("Base side length must be positive.")

    names = list(base.vertices)
    coords: dict[str, Vec3] = {}

    if base.type == "square":
        if len(names) < 4:
            names = ["A", "B", "C", "D"]
        h = a / 2.0
        pts = [_v3(-h, 0, -h), _v3(h, 0, -h), _v3(h, 0, h), _v3(-h, 0, h)]
        for nm, p in zip(names[:4], pts):
            coords[nm] = p

    elif base.type == "rectangle":
        if len(names) < 4:
            names = ["A", "B", "C", "D"]
        w = _to_float(base.width, params, a)
        l = _to_float(base.length, params, a * 1.4)
        hw, hl = w / 2.0, l / 2.0
        pts = [_v3(-hl, 0, -hw), _v3(hl, 0, -hw), _v3(hl, 0, hw), _v3(-hl, 0, hw)]
        for nm, p in zip(names[:4], pts):
            coords[nm] = p

    elif base.type == "equilateral_triangle":
        if len(names) < 3:
            names = ["A", "B", "C"]
        r = a / math.sqrt(3.0)
        pts = [
            _v3(-a / 2.0, 0, -r / 2.0),
            _v3(a / 2.0, 0, -r / 2.0),
            _v3(0.0, 0, r),
        ]
        for nm, p in zip(names[:3], pts):
            coords[nm] = p

    elif base.type == "right_triangle":
        if len(names) < 3:
            names = ["A", "B", "C"]
        ab = _to_float(base.width, params, a)
        ac = _to_float(base.length, params, a * 1.25)
        cx, cz = ab / 3.0, ac / 3.0
        pts = [
            _v3(-cx, 0, -cz),
            _v3(ab - cx, 0, -cz),
            _v3(-cx, 0, ac - cz),
        ]
        for nm, p in zip(names[:3], pts):
            coords[nm] = p

    elif base.type == "isosceles_triangle":
        if len(names) < 3:
            names = ["A", "B", "C"]
        h2 = _to_float(base.height_2d, params, a * 1.15)
        pts = [
            _v3(-a / 2.0, 0, -h2 / 3.0),
            _v3(a / 2.0, 0, -h2 / 3.0),
            _v3(0.0, 0, 2.0 * h2 / 3.0),
        ]
        for nm, p in zip(names[:3], pts):
            coords[nm] = p

    elif base.type in ("parallelogram", "rhombus"):
        if len(names) < 4:
            names = ["A", "B", "C", "D"]
        l = _to_float(base.length, params, a * 1.25 if base.type == "parallelogram" else a)
        w = _to_float(base.width, params, a)
        ang = math.radians(base.angle_deg or 60.0)
        dx = w * math.cos(ang)
        dz = w * math.sin(ang)
        raw = [_v3(0, 0, 0), _v3(l, 0, 0), _v3(l + dx, 0, dz), _v3(dx, 0, dz)]
        center = sum(raw) / 4.0
        for nm, p in zip(names[:4], raw):
            coords[nm] = p - center

    elif base.type == "trapezoid":
        if len(names) < 4:
            names = ["A", "B", "C", "D"]
        bottom = _to_float(base.length, params, a * 1.5)
        top = _to_float(base.top_side, params, a * 0.85)
        h2 = _to_float(base.height_2d, params, a)
        raw = [
            _v3(-bottom / 2.0, 0, -h2 / 2.0),
            _v3(bottom / 2.0, 0, -h2 / 2.0),
            _v3(top / 2.0, 0, h2 / 2.0),
            _v3(-top / 2.0, 0, h2 / 2.0),
        ]
        for nm, p in zip(names[:4], raw):
            coords[nm] = p

    return coords


def _apply_constraint(
    c: GeometryConstraint,
    coords: dict[str, Vec3],
    base_names: list[str],
    params: dict[str, float],
    segments_map: dict[tuple[str, str], Segment3D],
    faces: list[Face3D],
    primitives: list[PrimitiveSolid3D],
    metrics: list[MetricItem],
    step_id: int | None = None,
) -> None:
    def add_seg(u: str, v: str, style: str = "solid", color: str = "#cbd5e1", width: float = 2.0) -> None:
        key = tuple(sorted((u, v)))
        if key in segments_map:
            return
        segments_map[key] = Segment3D(
            id=f"{key[0]}-{key[1]}",
            from_pt=u,
            to_pt=v,
            style=style,  # type: ignore[arg-type]
            color=color,
            width=width,
            step_id=step_id,
        )

    if isinstance(c, ConstraintPerpToPlane):
        p_top, p_bot = c.segment
        if p_bot not in coords and p_top in coords:
            p_top, p_bot = p_bot, p_top
        if p_bot not in coords:
            raise MathKernelError(f"Base foot point '{p_bot}' not found for perpendicular_to_plane.")
        plane_pts = [coords[nm] for nm in c.plane if nm in coords]
        if len(plane_pts) < 3:
            raise MathKernelError(f"Plane {c.plane} requires at least 3 known points.")
        normal = _plane_normal(plane_pts)
        h = _to_float(c.length, params, 2.5)
        if h <= 0:
            raise MathKernelError("Perpendicular segment length must be positive.")
        coords[p_top] = coords[p_bot] + normal * h
        add_seg(p_top, p_bot, style="solid", color="#38bdf8", width=2.4)
        for v in base_names:
            if v != p_bot:
                add_seg(p_top, v, style="solid", color="#e2e8f0", width=2.0)
        # Side faces
        n = len(base_names)
        for i in range(n):
            v1, v2 = base_names[i], base_names[(i + 1) % n]
            faces.append(
                Face3D(
                    id=f"face-{p_top}-{v1}-{v2}",
                    vertices=[p_top, v1, v2],
                    color="#38bdf8",
                    opacity=0.14,
                    step_id=step_id,
                )
            )
        area = _polygon_area_xz([coords[nm] for nm in base_names])
        vol = area * h / 3.0
        h_txt, h_tex = _fmt_exact_latex(h, f"{p_top}{p_bot} = ")
        a_txt, a_tex = _fmt_exact_latex(area, "S_{\\text{đáy}} = ")
        v_txt, v_tex = _fmt_exact_latex(vol, "V = \\frac{1}{3} S_{\\text{đáy}} \\cdot h = ")
        metrics.append(MetricItem(label=f"Chiều cao {p_top}{p_bot}", value=h_txt, latex=h_tex))
        metrics.append(MetricItem(label="Diện tích đáy", value=a_txt, latex=a_tex))
        metrics.append(MetricItem(label="Thể tích khối chóp", value=v_txt, latex=v_tex))

    elif isinstance(c, ConstraintRegularPyramid):
        if not base_names:
            raise MathKernelError("Regular pyramid requires a base polygon.")
        center = sum(coords[nm] for nm in base_names) / len(base_names)
        center_name = "O"
        while center_name in coords:
            center_name += "'"
        coords[center_name] = center
        r_base = _dist(center, coords[base_names[0]])
        if c.height is not None:
            h = _to_float(c.height, params, 2.5)
        elif c.lateral_edge is not None:
            le = _to_float(c.lateral_edge, params, r_base * 1.6)
            if le <= r_base:
                raise MathKernelError(f"Lateral edge ({le:.3f}) must be greater than base circumradius ({r_base:.3f}).")
            h = math.sqrt(le * le - r_base * r_base)
        else:
            h = max(r_base * 1.45, 2.4)
        coords[c.apex] = center + _v3(0.0, h, 0.0)
        add_seg(c.apex, center_name, style="dashed", color="#ef4444", width=2.2)
        for v in base_names:
            add_seg(c.apex, v, style="solid", color="#e2e8f0", width=2.0)
        n = len(base_names)
        for i in range(n):
            v1, v2 = base_names[i], base_names[(i + 1) % n]
            faces.append(
                Face3D(
                    id=f"face-{c.apex}-{v1}-{v2}",
                    vertices=[c.apex, v1, v2],
                    color="#38bdf8",
                    opacity=0.14,
                    step_id=step_id,
                )
            )
        area = _polygon_area_xz([coords[nm] for nm in base_names])
        vol = area * h / 3.0
        h_txt, h_tex = _fmt_exact_latex(h, f"{c.apex}{center_name} = ")
        a_txt, a_tex = _fmt_exact_latex(area, "S_{\\text{đáy}} = ")
        v_txt, v_tex = _fmt_exact_latex(vol, "V = ")
        metrics.append(MetricItem(label=f"Đường cao {c.apex}{center_name}", value=h_txt, latex=h_tex))
        metrics.append(MetricItem(label="Diện tích đáy", value=a_txt, latex=a_tex))
        metrics.append(MetricItem(label="Thể tích khối chóp", value=v_txt, latex=v_tex))

    elif isinstance(c, ConstraintVerticalPrism):
        if len(c.top_vertices) != len(base_names):
            raise MathKernelError("top_vertices count must match base vertices count.")
        h = _to_float(c.height, params, 2.6)
        if h <= 0:
            raise MathKernelError("Prism height must be positive.")
        n = len(base_names)
        for b_nm, t_nm in zip(base_names, c.top_vertices):
            coords[t_nm] = coords[b_nm] + _v3(0.0, h, 0.0)
            add_seg(b_nm, t_nm, style="solid", color="#38bdf8", width=2.0)
        for i in range(n):
            t1, t2 = c.top_vertices[i], c.top_vertices[(i + 1) % n]
            b1, b2 = base_names[i], base_names[(i + 1) % n]
            add_seg(t1, t2, style="solid", color="#e2e8f0", width=2.0)
            faces.append(
                Face3D(
                    id=f"face-side-{b1}-{b2}",
                    vertices=[b1, b2, t2, t1],
                    color="#38bdf8",
                    opacity=0.13,
                    step_id=step_id,
                )
            )
        faces.append(
            Face3D(
                id="face-top",
                vertices=list(c.top_vertices),
                color="#22d3ee",
                opacity=0.18,
                step_id=step_id,
            )
        )
        area = _polygon_area_xz([coords[nm] for nm in base_names])
        vol = area * h
        h_txt, h_tex = _fmt_exact_latex(h, "h = ")
        a_txt, a_tex = _fmt_exact_latex(area, "S_{\\text{đáy}} = ")
        v_txt, v_tex = _fmt_exact_latex(vol, "V = S_{\\text{đáy}} \\cdot h = ")
        metrics.append(MetricItem(label="Chiều cao lăng trụ", value=h_txt, latex=h_tex))
        metrics.append(MetricItem(label="Diện tích đáy", value=a_txt, latex=a_tex))
        metrics.append(MetricItem(label="Thể tích lăng trụ", value=v_txt, latex=v_tex))

    elif isinstance(c, ConstraintMidpoint):
        a, b = c.of
        if a not in coords or b not in coords:
            raise MathKernelError(f"Midpoint endpoints '{a}', '{b}' not found.")
        coords[c.point] = (coords[a] + coords[b]) / 2.0

    elif isinstance(c, ConstraintRatioPoint):
        a, b = c.of
        if a not in coords or b not in coords:
            raise MathKernelError(f"Ratio point endpoints '{a}', '{b}' not found.")
        coords[c.point] = (1.0 - c.ratio) * coords[a] + c.ratio * coords[b]

    elif isinstance(c, ConstraintCentroid):
        pts = [coords[nm] for nm in c.of if nm in coords]
        if len(pts) < 2:
            raise MathKernelError(f"Centroid requires at least 2 valid points, got {c.of}.")
        coords[c.point] = sum(pts) / len(pts)

    elif isinstance(c, ConstraintFootOfPerpendicular):
        if c.from_point not in coords:
            raise MathKernelError(f"Point '{c.from_point}' not found.")
        p = coords[c.from_point]
        if c.onto_segment is not None:
            u, v = c.onto_segment
            if u not in coords or v not in coords:
                raise MathKernelError(f"Segment endpoints '{u}', '{v}' not found.")
            a_pt, b_pt = coords[u], coords[v]
            ab = b_pt - a_pt
            denom = float(np.dot(ab, ab))
            if denom < 1e-12:
                raise MathKernelError("Degenerate segment for foot of perpendicular.")
            t = float(np.dot(p - a_pt, ab) / denom)
            coords[c.point] = a_pt + t * ab
            add_seg(c.from_point, c.point, style="dashed", color="#ef4444", width=2.2)
            metrics.append(MetricItem(label=f"Khoảng cách {c.from_point}{c.point}", value=f"{_dist(p, coords[c.point]):.3f}"))
        elif c.onto_plane is not None:
            plane_pts = [coords[nm] for nm in c.onto_plane if nm in coords]
            if len(plane_pts) < 3:
                raise MathKernelError(f"Plane {c.onto_plane} needs at least 3 valid points.")
            n = _plane_normal(plane_pts)
            d = float(np.dot(p - plane_pts[0], n))
            coords[c.point] = p - d * n
            add_seg(c.from_point, c.point, style="dashed", color="#ef4444", width=2.2)
            metrics.append(MetricItem(label=f"Khoảng cách {c.from_point}{c.point}", value=f"{abs(d):.3f}"))
        else:
            raise MathKernelError("foot_of_perpendicular requires either onto_segment or onto_plane.")

    elif isinstance(c, ConstraintCone):
        r = _to_float(c.radius, params, 1.8)
        h = _to_float(c.height, params, 3.2)
        if r <= 0 or h <= 0:
            raise MathKernelError(f"Cone radius ({r}) and height ({h}) must be positive.")
        coords[c.center] = _v3(0.0, 0.0, 0.0)
        coords[c.apex] = _v3(0.0, h, 0.0)
        coords["A"] = _v3(r, 0.0, 0.0)
        coords["B"] = _v3(-r, 0.0, 0.0)
        primitives.append(
            PrimitiveSolid3D(
                id="cone-main",
                kind="cone",
                center=(0.0, h / 2.0, 0.0),
                radius=r,
                height=h,
                color="#38bdf8",
                opacity=0.26,
            )
        )
        add_seg(c.apex, c.center, style="dashed", color="#ef4444", width=2.2)
        add_seg(c.center, "A", style="dashed", color="#22d3ee", width=2.0)
        add_seg(c.apex, "A", style="solid", color="#e2e8f0", width=2.2)
        add_seg(c.apex, "B", style="solid", color="#e2e8f0", width=2.0)
        l_slant = math.sqrt(r * r + h * h)
        vol = math.pi * r * r * h / 3.0
        s_xq = math.pi * r * l_slant
        metrics.append(MetricItem(label="Bán kính r", value=f"{r:.3f}"))
        metrics.append(MetricItem(label="Đường sinh l", value=f"{l_slant:.3f}"))
        metrics.append(MetricItem(label="Diện tích xung quanh", value=f"{s_xq:.3f}", latex=f"S_{{xq}} = \\pi r l \\approx {s_xq:.3f}"))
        metrics.append(MetricItem(label="Thể tích khối nón", value=f"{vol:.3f}", latex=f"V = \\frac{{1}}{{3}}\\pi r^2 h \\approx {vol:.3f}"))

    elif isinstance(c, ConstraintCylinder):
        r = _to_float(c.radius, params, 1.5)
        h = _to_float(c.height, params, 3.0)
        if r <= 0 or h <= 0:
            raise MathKernelError(f"Cylinder radius ({r}) and height ({h}) must be positive.")
        coords[c.bottom_center] = _v3(0.0, 0.0, 0.0)
        coords[c.top_center] = _v3(0.0, h, 0.0)
        coords["A"] = _v3(r, 0.0, 0.0)
        coords["A'"] = _v3(r, h, 0.0)
        primitives.append(
            PrimitiveSolid3D(
                id="cylinder-main",
                kind="cylinder",
                center=(0.0, h / 2.0, 0.0),
                radius=r,
                height=h,
                color="#22d3ee",
                opacity=0.24,
            )
        )
        add_seg(c.bottom_center, c.top_center, style="dashed", color="#ef4444", width=2.2)
        add_seg(c.bottom_center, "A", style="dashed", color="#fbbf24", width=2.0)
        add_seg("A", "A'", style="solid", color="#e2e8f0", width=2.0)
        vol = math.pi * r * r * h
        s_xq = 2 * math.pi * r * h
        metrics.append(MetricItem(label="Diện tích xung quanh", value=f"{s_xq:.3f}", latex=f"S_{{xq}} = 2\\pi rh \\approx {s_xq:.3f}"))
        metrics.append(MetricItem(label="Thể tích khối trụ", value=f"{vol:.3f}", latex=f"V = \\pi r^2 h \\approx {vol:.3f}"))

    elif isinstance(c, ConstraintSphere):
        if c.circumscribe_all and len(coords) >= 4:
            pts = np.array(list(coords.values()), dtype=np.float64)
            center = pts.mean(axis=0)
            r = float(np.max(np.linalg.norm(pts - center, axis=1)))
        else:
            center = _v3(0.0, 0.0, 0.0)
            r = _to_float(c.radius, params, 2.0)
        if r <= 0:
            raise MathKernelError(f"Sphere radius ({r}) must be positive.")
        coords[c.center] = center
        primitives.append(
            PrimitiveSolid3D(
                id=f"sphere-{c.center}",
                kind="sphere",
                center=_tup(center),
                radius=r,
                color="#60a5fa",
                opacity=0.16,
            )
        )
        vol = (4.0 / 3.0) * math.pi * r ** 3
        area = 4.0 * math.pi * r ** 2
        metrics.append(MetricItem(label="Bán kính mặt cầu", value=f"{r:.3f}"))
        metrics.append(MetricItem(label="Diện tích mặt cầu", value=f"{area:.3f}", latex=f"S = 4\\pi R^2 \\approx {area:.3f}"))
        metrics.append(MetricItem(label="Thể tích khối cầu", value=f"{vol:.3f}", latex=f"V = \\frac{{4}}{{3}}\\pi R^3 \\approx {vol:.3f}"))

    elif isinstance(c, ConstraintSectionPlane):
        valid = [v for v in c.vertices if v in coords]
        if len(valid) >= 3:
            faces.append(
                Face3D(
                    id=f"section-{c.name}",
                    vertices=valid,
                    color=c.color,
                    opacity=c.opacity,
                    is_section=True,
                    step_id=step_id,
                )
            )
            for i in range(len(valid)):
                add_seg(valid[i], valid[(i + 1) % len(valid)], style="solid", color=c.color, width=2.6)


def _resolve_steps(
    raw_steps: list[SolutionStepDSL],
    coords: dict[str, Vec3],
    base_names: list[str],
    params: dict[str, float],
    segments_map: dict[tuple[str, str], Segment3D],
    faces: list[Face3D],
    angles: list[Angle3D],
    primitives: list[PrimitiveSolid3D],
    metrics: list[MetricItem],
) -> list[ResolvedStep]:
    resolved: list[ResolvedStep] = []
    for st in raw_steps:
        for c in st.construct:
            _apply_constraint(c, coords, base_names, params, segments_map, faces, primitives, metrics, step_id=st.step_id)

        hl_segs: list[str] = []
        hl_angles: list[str] = []
        hl_pts: list[str] = []

        for hl in st.highlights:
            if hl.type == "segment" and hl.from_pt and hl.to_pt:
                if hl.from_pt in coords and hl.to_pt in coords:
                    key = tuple(sorted((hl.from_pt, hl.to_pt)))
                    seg_id = f"{key[0]}-{key[1]}"
                    if key not in segments_map:
                        segments_map[key] = Segment3D(
                            id=seg_id,
                            from_pt=hl.from_pt,
                            to_pt=hl.to_pt,
                            style=hl.style,
                            color=hl.color,
                            width=3.0,
                            label=hl.label,
                            step_id=st.step_id,
                        )
                    else:
                        # Emphasize existing segment color slightly on step highlight
                        pass
                    hl_segs.append(seg_id)
            elif hl.type == "angle" and hl.points and len(hl.points) == 3:
                p1, v, p2 = hl.points
                if p1 in coords and v in coords and p2 in coords:
                    deg = _angle_deg(coords[p1], coords[v], coords[p2])
                    ang_id = f"ang-{p1}-{v}-{p2}-{st.step_id}"
                    angles.append(
                        Angle3D(
                            id=ang_id,
                            points=(p1, v, p2),
                            degrees=deg,
                            label=hl.label or f"{deg:.1f}°",
                            color=hl.color,
                            step_id=st.step_id,
                        )
                    )
                    hl_angles.append(ang_id)
                    metric_label = f"Góc ∠{p1}{v}{p2}"
                    if not any(m.label == metric_label for m in metrics):
                        metrics.append(
                            MetricItem(
                                label=metric_label,
                                value=f"{deg:.2f}°",
                                latex=f"\\widehat{{{p1}{v}{p2}}} \\approx {deg:.1f}^\\circ",
                            )
                        )
            elif hl.type == "point" and hl.points:
                for p_nm in hl.points:
                    if p_nm in coords:
                        hl_pts.append(p_nm)

        tp_normal = None
        tp_center = None
        if st.target_plane:
            p_list = [coords[nm] for nm in st.target_plane if nm in coords]
            if len(p_list) >= 3:
                tp_normal = _tup(_plane_normal(p_list))
                tp_center = _tup(sum(p_list) / len(p_list))

        resolved.append(
            ResolvedStep(
                step_id=st.step_id,
                title=st.title,
                explanation=st.explanation,
                highlight_segment_ids=hl_segs,
                highlight_angle_ids=hl_angles,
                highlight_point_ids=hl_pts,
                camera_position=st.camera_position,
                target_plane_normal=tp_normal,
                target_plane_center=tp_center,
            )
        )
    return resolved


def compile_solid_geometry(dsl: SolidGeometryDSL) -> SceneGraph:
    coords: dict[str, Vec3] = {}
    base_names: list[str] = []
    segments_map: dict[tuple[str, str], Segment3D] = {}
    faces: list[Face3D] = []
    angles: list[Angle3D] = []
    primitives: list[PrimitiveSolid3D] = []
    metrics: list[MetricItem] = []
    params: dict[str, float] = {"a": 2.0, **dsl.parameters}

    if dsl.base is not None:
        coords = _build_base_vertices(dsl.base, params)
        base_names = list(coords.keys())
        n = len(base_names)
        for i in range(n):
            u, v = base_names[i], base_names[(i + 1) % n]
            key = tuple(sorted((u, v)))
            segments_map[key] = Segment3D(
                id=f"{key[0]}-{key[1]}",
                from_pt=u,
                to_pt=v,
                style="solid",
                color="#e2e8f0",
                width=2.2,
            )
        faces.append(
            Face3D(
                id="face-base",
                vertices=base_names,
                color="#1e293b",
                opacity=0.45,
                is_base=True,
            )
        )

    pending: list[GeometryConstraint] = list(dsl.constraints)
    while pending:
        next_pending: list[GeometryConstraint] = []
        last_err: MathKernelError | None = None
        progressed = False
        for c in pending:
            if isinstance(c, ConstraintSectionPlane) and any(v not in coords for v in c.vertices):
                next_pending.append(c)
                continue
            try:
                _apply_constraint(c, coords, base_names, params, segments_map, faces, primitives, metrics)
                progressed = True
            except MathKernelError as exc:
                last_err = exc
                next_pending.append(c)
        if not next_pending:
            break
        if not progressed:
            for c in next_pending:
                if isinstance(c, ConstraintSectionPlane):
                    _apply_constraint(c, coords, base_names, params, segments_map, faces, primitives, metrics)
                else:
                    raise last_err or MathKernelError("Unsolvable constraint dependencies.")
            break
        pending = next_pending

    resolved_steps = _resolve_steps(
        dsl.steps, coords, base_names, params, segments_map, faces, angles, primitives, metrics
    )

    points = [
        Point3D(id=nm, label=nm, position=_tup(pos))
        for nm, pos in coords.items()
    ]
    bbox = _compute_bbox([p.position for p in points])
    if primitives:
        # Ensure bounding box encompasses cones/cylinders/spheres
        extra: list[tuple[float, float, float]] = [p.position for p in points]
        for pr in primitives:
            cx, cy, cz = pr.center
            extra.append((cx - pr.radius, cy - max(pr.radius, pr.height / 2), cz - pr.radius))
            extra.append((cx + pr.radius, cy + max(pr.radius, pr.height / 2), cz + pr.radius))
        bbox = _compute_bbox(extra)

    return SceneGraph(
        domain="solid_geometry",
        title=dsl.title,
        problem_statement=dsl.problem_statement,
        points=points,
        segments=list(segments_map.values()),
        faces=faces,
        angles=angles,
        primitives=primitives,
        metrics=metrics,
        steps=resolved_steps,
        bounding_box=bbox,
        camera_hint=_camera_for_bbox(bbox),
        source_dsl=dsl.model_dump(by_alias=True),
    )


def _eval_real_with_mask(expr: sp.Expr, x_sym: sp.Symbol, xs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    fn = sp.lambdify(x_sym, expr, modules=["numpy"])
    with np.errstate(all="ignore"):
        raw = np.asarray(fn(xs))
    if raw.ndim == 0:
        raw = np.full(xs.shape, raw.item(), dtype=raw.dtype)
    if np.iscomplexobj(raw):
        real_part = np.real(raw).astype(np.float64)
        imag_part = np.imag(raw).astype(np.float64)
        valid = (np.abs(imag_part) < 1e-6) & np.isfinite(real_part)
        return np.where(valid, real_part, 0.0), valid
    if raw.dtype == object:
        arr = np.zeros(xs.shape, dtype=np.float64)
        valid = np.zeros(xs.shape, dtype=bool)
        for idx, val in enumerate(np.ravel(raw)):
            try:
                c = complex(val)
                if abs(c.imag) < 1e-6 and math.isfinite(c.real):
                    arr[idx] = c.real
                    valid[idx] = True
            except Exception:
                pass
        return arr, valid
    ys = np.asarray(raw, dtype=np.float64)
    valid = np.isfinite(ys)
    return np.where(valid, ys, 0.0), valid


def _safe_eval_func(expr: sp.Expr, x_sym: sp.Symbol, xs: np.ndarray) -> np.ndarray:
    vals, _ = _eval_real_with_mask(expr, x_sym, xs)
    return vals


def _numeric_integrate(fn_expr: sp.Expr, x_sym: sp.Symbol, a: float, b: float) -> float:
    xs = np.linspace(a, b, 2001)
    ys = _safe_eval_func(fn_expr, x_sym, xs)
    return float(np.trapezoid(ys, xs))


def compile_calculus_3d(dsl: Calculus3DDSL) -> SceneGraph:
    a = _to_float(dsl.bounds.a, dsl.parameters, 0.0)
    b = _to_float(dsl.bounds.b, dsl.parameters, 4.0)
    if b <= a:
        raise MathKernelError(f"Upper bound b ({b}) must be greater than lower bound a ({a}).")

    xs = np.linspace(a, b, 240)
    curves: list[CalculusCurveData] = []
    parsed_fns: list[tuple[sp.Symbol, sp.Expr, str]] = []
    x_sym = sp.Symbol("x", real=True)

    for fn_spec in dsl.functions:
        sym, expr = parse_function_expr(fn_spec.expr, variable_name="x", params=dsl.parameters)
        x_sym = sym
        parsed_fns.append((sym, expr, fn_spec.color))
        ys = _safe_eval_func(expr, sym, xs)
        samples = [CalculusCurvePoint(x=round(float(xv), 4), y=round(float(yv), 4)) for xv, yv in zip(xs, ys)]
        curves.append(
            CalculusCurveData(
                id=fn_spec.id,
                label=fn_spec.label or f"y = {fn_spec.expr}",
                expr=fn_spec.expr,
                color=fn_spec.color,
                samples=samples,
            )
        )

    metrics: list[MetricItem] = []
    exact_latex = ""
    num_val = 0.0
    value_label = "V"
    value_unit = "đvtt"
    sample_slices: list[CalculusSliceData] = []

    if dsl.subtype == "solid_of_revolution":
        if not parsed_fns:
            raise MathKernelError("solid_of_revolution requires at least 1 function.")
        f1 = parsed_fns[0][1]
        f2 = parsed_fns[1][1] if len(parsed_fns) > 1 else sp.Integer(0)
        integrand = sp.pi * sp.Abs(f1**2 - f2**2)
        eval_xs = np.linspace(a, b, 2001)
        y1_vals, y1_valid = _eval_real_with_mask(f1, x_sym, eval_xs)
        y2_vals, y2_valid = _eval_real_with_mask(f2, x_sym, eval_xs)
        valid_mask = y1_valid & y2_valid
        has_non_real = not bool(np.all(valid_mask))

        if has_non_real:
            vol_integrand = np.where(valid_mask, np.pi * np.abs(y1_vals**2 - y2_vals**2), 0.0)
            num_val = float(np.trapezoid(vol_integrand, eval_xs))
            exact_txt, exact_latex = _fmt_exact_latex(num_val, "V = ")
        else:
            try:
                a_sym = sp.nsimplify(a, tolerance=1e-6)
                b_sym = sp.nsimplify(b, tolerance=1e-6)
                sym_val = sp.integrate(sp.pi * (f1**2 - f2**2), (x_sym, a_sym, b_sym))
                val_float = abs(float(sp.re(sym_val.evalf())))
                if not math.isfinite(val_float):
                    raise ValueError("Non-finite integral")
                num_val = val_float
                # Keep exact symbolic radical / pi form (no decimal approximation)
                if not sym_val.has(sp.Integral):
                    clean_exact = sp.nsimplify(sp.Abs(sym_val), _RADICAL_BASIS, tolerance=1e-6)
                    exact_txt, exact_latex = _fmt_exact_latex(clean_exact, "V = ")
                else:
                    exact_txt, exact_latex = _fmt_exact_latex(num_val, "V = ")
            except Exception:
                num_val = _numeric_integrate(integrand, x_sym, a, b)
                exact_txt, exact_latex = _fmt_exact_latex(num_val, "V = ")
        metrics.append(MetricItem(label="Thể tích khối tròn xoay", value=f"{exact_txt} đvtt", latex=exact_latex))

        s_xs = np.linspace(a, b, 25)
        y1s = np.abs(_safe_eval_func(f1, x_sym, s_xs))
        y2s = np.abs(_safe_eval_func(f2, x_sym, s_xs))
        for xv, u, v in zip(s_xs, y1s, y2s):
            hi, lo = max(float(u), float(v)), min(float(u), float(v))
            sample_slices.append(
                CalculusSliceData(
                    x=round(float(xv), 4),
                    y_outer=round(hi, 4),
                    y_inner=round(lo, 4),
                    area=round(math.pi * (hi * hi - lo * lo), 4),
                )
            )

    elif dsl.subtype == "area_between_curves":
        if not parsed_fns:
            raise MathKernelError("area_between_curves requires at least 1 function.")
        value_label = "S"
        value_unit = "đvdt"
        f1 = parsed_fns[0][1]
        f2 = parsed_fns[1][1] if len(parsed_fns) > 1 else sp.Integer(0)
        integrand = sp.Abs(f1 - f2)
        num_val = _numeric_integrate(integrand, x_sym, a, b)
        exact_latex = f"S = \\int_{{{a:g}}}^{{{b:g}}} |f(x) - g(x)|\\,dx \\approx {num_val:.4f}"
        metrics.append(MetricItem(label="Diện tích hình phẳng", value=f"{num_val:.4f} đvdt", latex=exact_latex))

        s_xs = np.linspace(a, b, 25)
        y1s = _safe_eval_func(f1, x_sym, s_xs)
        y2s = _safe_eval_func(f2, x_sym, s_xs)
        for xv, u, v in zip(s_xs, y1s, y2s):
            sample_slices.append(
                CalculusSliceData(
                    x=round(float(xv), 4),
                    y_outer=round(float(max(u, v)), 4),
                    y_inner=round(float(min(u, v)), 4),
                    area=round(abs(float(u - v)), 4),
                )
            )

    elif dsl.subtype == "cross_section_volume":
        if dsl.cross_section_area_expr:
            sym, s_expr = parse_function_expr(dsl.cross_section_area_expr, variable_name="x", params=dsl.parameters)
            x_sym = sym
        elif parsed_fns:
            f1 = parsed_fns[0][1]
            if dsl.cross_section_shape == "semicircle":
                s_expr = sp.pi * f1**2 / 8
            elif dsl.cross_section_shape == "equilateral_triangle":
                s_expr = sp.sqrt(3) * f1**2 / 4
            else:
                s_expr = f1**2
        else:
            raise MathKernelError("cross_section_volume requires cross_section_area_expr or a function.")

        num_val = _numeric_integrate(sp.Abs(s_expr), x_sym, a, b)
        exact_latex = f"V = \\int_{{{a:g}}}^{{{b:g}}} S(x)\\,dx \\approx {num_val:.4f}"
        metrics.append(MetricItem(label="Thể tích vật thể", value=f"{num_val:.4f} đvtt", latex=exact_latex))

        s_xs = np.linspace(a, b, 25)
        s_vals = np.abs(_safe_eval_func(s_expr, x_sym, s_xs))
        for xv, sv in zip(s_xs, s_vals):
            side = math.sqrt(max(float(sv), 0.0))
            sample_slices.append(
                CalculusSliceData(
                    x=round(float(xv), 4),
                    y_outer=round(side, 4),
                    y_inner=0.0,
                    area=round(float(sv), 4),
                )
            )

    max_y = max(
        [abs(pt.y) for c in curves for pt in c.samples] + [1.5]
    )
    all_ys = [pt.y for c in curves for pt in c.samples] + [0.0]
    min_y_val, max_y_val = min(all_ys), max(all_ys)
    mid_x = (a + b) / 2.0
    mid_y = (min_y_val + max_y_val) / 2.0
    half_span_x = max((b - a) / 2.0, 2.0)
    half_span_y = max((max_y_val - min_y_val) / 2.0, 2.0)
    radius_calc = max(half_span_x, half_span_y, 2.5)
    bbox = BoundingBox3D(
        min=(round(a, 3), round(min_y_val if dsl.subtype == "area_between_curves" else -max_y, 3), round(0.0 if dsl.subtype == "area_between_curves" else -max_y, 3)),
        max=(round(b, 3), round(max_y_val if dsl.subtype == "area_between_curves" else max_y, 3), round(0.0 if dsl.subtype == "area_between_curves" else max_y, 3)),
        center=(round(mid_x, 3), round(mid_y if dsl.subtype == "area_between_curves" else 0.0, 3), 0.0),
        radius=round(radius_calc, 3),
    )

    if dsl.subtype == "area_between_curves":
        cam_hint = (round(mid_x, 3), round(mid_y, 3), round(max(radius_calc * 3.75, 11.2), 3))
    else:
        cam_hint = _camera_for_bbox(bbox, elev=0.36, azim=1.02)

    resolved_steps = [
        ResolvedStep(
            step_id=st.step_id,
            title=st.title,
            explanation=st.explanation,
            camera_position=st.camera_position,
        )
        for st in dsl.steps
    ]

    calc_data = CalculusData(
        subtype=dsl.subtype,
        bounds=(a, b),
        curves=curves,
        cross_section_shape=dsl.cross_section_shape,
        cross_section_area_expr=dsl.cross_section_area_expr,
        default_slices=dsl.visualization.default_slices,
        allow_riemann_slider=dsl.visualization.allow_riemann_slider,
        revolution_angle_deg=dsl.visualization.revolution_angle_deg,
        exact_value_latex=exact_latex,
        numeric_value=round(num_val, 6),
        value_label=value_label,
        value_unit=value_unit,
        sample_slices=sample_slices,
    )

    return SceneGraph(
        domain="calculus_3d",
        title=dsl.title,
        problem_statement=dsl.problem_statement,
        calculus=calc_data,
        metrics=metrics,
        steps=resolved_steps,
        bounding_box=bbox,
        camera_hint=cam_hint,
        source_dsl=dsl.model_dump(by_alias=True),
    )


def compile_oxyz(dsl: OxyzDSL) -> SceneGraph:
    # Map math (x, y, z) where z is UP to Three.js (x, z, -y) for natural right-handed visual orientation
    def map_pt(p: tuple[float, float, float]) -> tuple[float, float, float]:
        return (round(p[0], 4), round(p[2], 4), round(-p[1], 4))

    points = [
        Point3D(id=pt.name, label=f"{pt.name}({pt.coords[0]:g}; {pt.coords[1]:g}; {pt.coords[2]:g})", position=map_pt(pt.coords), color=pt.color)
        for pt in dsl.points
    ]

    metrics: list[MetricItem] = []
    for pl in dsl.planes:
        eq = f"{pl.a:g}x + {pl.b:g}y + {pl.c:g}z + {pl.d:g} = 0"
        metrics.append(MetricItem(label=f"Mặt phẳng ({pl.name})", value=eq))
        # Calculate distance from each point to this plane
        norm = math.sqrt(pl.a**2 + pl.b**2 + pl.c**2)
        if norm > 1e-9:
            for pt in dsl.points[:3]:
                dist = abs(pl.a * pt.coords[0] + pl.b * pt.coords[1] + pl.c * pt.coords[2] + pl.d) / norm
                metrics.append(MetricItem(label=f"d({pt.name}, ({pl.name}))", value=f"{dist:.3f}"))

    for sp_obj in dsl.spheres:
        metrics.append(
            MetricItem(
                label=f"Mặt cầu ({sp_obj.name})",
                value=f"Tâm {sp_obj.center}, R = {sp_obj.radius:g}",
            )
        )

    positions = [p.position for p in points]
    for sp_obj in dsl.spheres:
        cx, cy, cz = map_pt(sp_obj.center)
        r = sp_obj.radius
        positions.extend([(cx - r, cy - r, cz - r), (cx + r, cy + r, cz + r)])
    bbox = _compute_bbox(positions)

    resolved_steps = [
        ResolvedStep(
            step_id=st.step_id,
            title=st.title,
            explanation=st.explanation,
            camera_position=st.camera_position,
        )
        for st in dsl.steps
    ]

    return SceneGraph(
        domain="oxyz",
        title=dsl.title,
        problem_statement=dsl.problem_statement,
        points=points,
        oxyz_planes=dsl.planes,
        oxyz_lines=dsl.lines,
        oxyz_spheres=dsl.spheres,
        metrics=metrics,
        steps=resolved_steps,
        bounding_box=bbox,
        camera_hint=_camera_for_bbox(bbox, elev=0.58, azim=0.78),
        source_dsl=dsl.model_dump(by_alias=True),
    )


def compile_dsl(raw_dsl: dict[str, Any]) -> SceneGraph:
    """Validate and compile any MathDSL dict into a normalized SceneGraph."""
    domain = raw_dsl.get("domain")
    if domain == "solid_geometry":
        parsed = SolidGeometryDSL.model_validate(raw_dsl)
        return compile_solid_geometry(parsed)
    if domain == "calculus_3d":
        parsed_c = Calculus3DDSL.model_validate(raw_dsl)
        return compile_calculus_3d(parsed_c)
    if domain == "oxyz":
        parsed_o = OxyzDSL.model_validate(raw_dsl)
        return compile_oxyz(parsed_o)
    raise MathKernelError(f"Unsupported domain: {domain!r}. Expected 'solid_geometry', 'calculus_3d', or 'oxyz'.")
