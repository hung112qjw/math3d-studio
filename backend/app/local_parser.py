"""Lightweight offline rule-based parser for common Vietnamese THPT math prompts.

Acts as a graceful local fallback when no AI API key (Gemini/Groq/OpenRouter) is configured
or when AI providers fail/exhaust retries. Always produces valid, compilable MathDSL.
"""

from __future__ import annotations

import re
from typing import Any

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from app.safe_expr import UnsafeExpressionError, _normalize_latex_like, parse_function_expr

_OXYZ_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)


_CALC_STOP_RE = re.compile(
    r"(?:,|;|\n|\b(?:và|với|trên|đoạn|quanh|trục|ox|oy|tại|bởi|từ|đến|khi|giới\s+hạn)\b|(?=[yx]\s*=))",
    flags=re.IGNORECASE,
)

_OXYZ_POINT_RE = re.compile(
    r"\b([A-Z]'?)\s*\(\s*(-?\d+(?:\.\d+)?)\s*[;,]\s*(-?\d+(?:\.\d+)?)\s*[;,]\s*(-?\d+(?:\.\d+)?)\s*\)"
)

_OXYZ_PLANE_RE = re.compile(
    r"(?:\(([A-Za-z0-9_]+)\)\s*:\s*)?([+-]?\s*(?:\d+(?:\.\d+)?\s*\*?\s*)?[xyz](?:\s*[+-]\s*(?:\d+(?:\.\d+)?\s*\*?\s*)?[xyz]|\s*[+-]\s*\d+(?:\.\d+)?)*\s*=\s*[+-]?\s*\d+(?:\.\d+)?)",
    flags=re.IGNORECASE,
)


def _extract_calculus_functions(text: str) -> list[str]:
    clean_fns: list[str] = []
    for match in re.finditer(r"y\s*=\s*", text, flags=re.IGNORECASE):
        tail = text[match.end() :]
        chunk = _CALC_STOP_RE.split(tail, maxsplit=1)[0]
        f_clean = chunk.strip().rstrip(".")
        if not f_clean:
            continue
        # Normalize symbols using safe_expr rules and validate compilability
        norm = _normalize_latex_like(f_clean)
        try:
            parse_function_expr(norm, variable_name="x")
        except UnsafeExpressionError:
            continue
        clean_fns.append(norm)
        if len(clean_fns) >= 2:
            break
    if not clean_fns:
        return ["sqrt(x)", "0"]
    return clean_fns


def _extract_calculus_bounds(text: str) -> tuple[float, float]:
    x_bounds = re.findall(r"x\s*=\s*(-?\d+(?:\.\d+)?)", text, flags=re.IGNORECASE)
    if len(x_bounds) >= 2:
        a_val = float(x_bounds[0])
        b_val = float(x_bounds[1])
    else:
        bracket = re.search(
            r"\[\s*(-?\d+(?:\.\d+)?)\s*[;,]\s*(-?\d+(?:\.\d+)?)\s*\]",
            text,
        )
        if bracket:
            a_val = float(bracket.group(1))
            b_val = float(bracket.group(2))
        elif len(x_bounds) == 1:
            a_val = float(x_bounds[0])
            b_val = a_val + 4.0
        else:
            a_val, b_val = 0.0, 4.0

    if b_val < a_val:
        a_val, b_val = b_val, a_val
    if b_val <= a_val:
        b_val = a_val + 1.0
    return a_val, b_val


def _parse_oxyz_plane_coeffs(eq_str: str) -> tuple[float, float, float, float] | None:
    if "=" not in eq_str:
        return None
    lhs_raw, rhs_raw = eq_str.split("=", 1)
    try:
        x, y, z = sp.symbols("x y z", real=True)
        norm_lhs = _normalize_latex_like(lhs_raw)
        norm_rhs = _normalize_latex_like(rhs_raw)
        expr = parse_expr(
            f"({norm_lhs}) - ({norm_rhs})",
            local_dict={"x": x, "y": y, "z": z},
            transformations=_OXYZ_TRANSFORMATIONS,
            evaluate=True,
        )
        poly = sp.Poly(sp.expand(expr), x, y, z)
        if poly.total_degree() != 1:
            return None
        a = float(poly.coeff_monomial(x))
        b = float(poly.coeff_monomial(y))
        c = float(poly.coeff_monomial(z))
        d = float(poly.coeff_monomial(1))
        if abs(a) + abs(b) + abs(c) < 1e-9:
            return None
        return (a, b, c, d)
    except Exception:
        return None


def _parse_oxyz(text: str) -> dict[str, Any]:
    palette = ["#f59e0b", "#38bdf8", "#10b981", "#f472b6"]
    points: list[dict[str, Any]] = []
    seen_pts: set[str] = set()
    for m in _OXYZ_POINT_RE.finditer(text):
        nm = m.group(1)
        if nm in seen_pts:
            continue
        seen_pts.add(nm)
        points.append(
            {
                "name": nm,
                "coords": [float(m.group(2)), float(m.group(3)), float(m.group(4))],
                "color": palette[len(points) % len(palette)],
            }
        )

    planes: list[dict[str, Any]] = []
    for idx, m in enumerate(_OXYZ_PLANE_RE.finditer(text)):
        coeffs = _parse_oxyz_plane_coeffs(m.group(2))
        if coeffs is not None:
            a, b, c, d = coeffs
            planes.append(
                {
                    "name": m.group(1) or ("P" if idx == 0 else f"P{idx + 1}"),
                    "a": a,
                    "b": b,
                    "c": c,
                    "d": d,
                    "color": "#22d3ee",
                    "opacity": 0.25,
                }
            )

    spheres: list[dict[str, Any]] = []
    sph_match = re.search(
        r"(?:mặt\s+cầu|cầu)\s*(?:\(([A-Za-z0-9_]+)\))?.*?bán\s+kính\s*(?:R\s*=\s*)?(\d+(?:\.\d+)?)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if sph_match:
        radius = float(sph_match.group(2))
        if radius > 0:
            center_coords = points[0]["coords"] if points else [0.0, 0.0, 0.0]
            spheres.append(
                {
                    "name": sph_match.group(1) or "S",
                    "center": center_coords,
                    "radius": radius,
                    "color": "#60a5fa",
                    "opacity": 0.18,
                }
            )

    if not points and not planes and not spheres:
        points = [{"name": "A", "coords": [1.0, 2.0, 3.0], "color": "#f59e0b"}]
        planes = [{"name": "P", "a": 1.0, "b": 1.0, "c": 1.0, "d": -3.0, "color": "#22d3ee", "opacity": 0.25}]

    return {
        "domain": "oxyz",
        "title": "Hệ tọa độ Oxyz (Local Parser)",
        "problem_statement": text.strip(),
        "points": points,
        "planes": planes,
        "lines": [],
        "spheres": spheres,
        "steps": [
            {
                "step_id": 1,
                "title": "Phân tích tọa độ Oxyz (Local Parser)",
                "explanation": "Đã trích xuất các điểm, mặt phẳng và mặt cầu trong không gian $Oxyz$.",
            }
        ],
    }


def parse_local_fallback(text: str) -> dict[str, Any]:
    low = text.lower()

    # 1. Cone & Cylinder BEFORE generic "tròn xoay" calculus check
    if "hình nón" in low or "khối nón" in low:
        return {
            "domain": "solid_geometry",
            "title": "Hình nón tròn xoay (Local Parser)",
            "problem_statement": text.strip(),
            "parameters": {"a": 1.8},
            "solid_kind": "cone",
            "constraints": [
                {"type": "cone", "apex": "S", "center": "O", "radius": "a", "height": "a * 1.6"},
            ],
            "steps": [
                {
                    "step_id": 1,
                    "title": "Mô hình mặc định hình nón",
                    "explanation": "Dựng hình nón chuẩn $S$ đỉnh, $O$ tâm đáy. Thêm API key Gemini/Groq vào `.env` để trích xuất chính xác mọi tham số từ đề bài tự do.",
                }
            ],
        }

    if "hình trụ" in low or "khối trụ" in low:
        return {
            "domain": "solid_geometry",
            "title": "Hình trụ tròn xoay (Local Parser)",
            "problem_statement": text.strip(),
            "parameters": {"a": 1.6},
            "solid_kind": "cylinder",
            "constraints": [
                {"type": "cylinder", "bottom_center": "O", "top_center": "O'", "radius": "a", "height": "a * 2"},
            ],
            "steps": [],
        }

    # 2. Oxyz analytic geometry (avoid misclassifying solid geometry with circumsphere)
    has_solid_shape = any(
        k in low
        for k in (
            "hình chóp",
            "khối chóp",
            "tứ diện",
            "lăng trụ",
            "hình hộp",
            "hình lập phương",
            "hình nón",
            "khối nón",
            "hình trụ",
            "khối trụ",
        )
    )
    has_oxyz_point = bool(_OXYZ_POINT_RE.search(text))
    has_oxyz_plane = bool(_OXYZ_PLANE_RE.search(text))
    if "oxyz" in low or (
        not has_solid_shape
        and (
            "mặt cầu" in low
            or (has_oxyz_point and ("tọa độ" in low or "mặt phẳng" in low or has_oxyz_plane))
            or (has_oxyz_plane and "mặt phẳng" in low)
        )
    ):
        return _parse_oxyz(text)

    # 3. Calculus: solid of revolution or area between curves
    has_y_eq = bool(re.search(r"y\s*=", text, flags=re.IGNORECASE))
    if any(k in low for k in ("tròn xoay", "quanh ox", "quanh trục ox", "tích phân", "diện tích hình phẳng")) or (
        "diện tích" in low and has_y_eq
    ):
        is_area = "diện tích" in low and "tròn xoay" not in low
        clean_fns = _extract_calculus_functions(text)
        a_val, b_val = _extract_calculus_bounds(text)

        fn_specs = [
            {"id": f"f{i + 1}", "expr": expr, "label": f"y = {expr}", "color": "#38bdf8" if i == 0 else "#f59e0b"}
            for i, expr in enumerate(clean_fns)
        ]
        if len(fn_specs) == 1:
            fn_specs.append({"id": "f2", "expr": "0", "label": "y = 0", "color": "#94a3b8"})

        return {
            "domain": "calculus_3d",
            "title": "Diện tích hình phẳng (Local Parser)" if is_area else "Khối tròn xoay quanh Ox (Local Parser)",
            "problem_statement": text.strip(),
            "subtype": "area_between_curves" if is_area else "solid_of_revolution",
            "axis": "Ox",
            "bounds": {"a": a_val, "b": b_val},
            "functions": fn_specs,
            "visualization": {
                "default_slices": 24,
                "allow_riemann_slider": True,
                "revolution_angle_deg": 0 if is_area else 360,
            },
            "steps": [
                {
                    "step_id": 1,
                    "title": "Phân tích cục bộ (Local Parser)",
                    "explanation": f"Hệ thống nhận diện hàm số {', '.join('$y=' + f['expr'] + '$' for f in fn_specs)} trên đoạn $[{a_val:g}; {b_val:g}]$ và giải tích phân chính xác bằng SymPy.",
                }
            ],
        }

    # 4. Prism
    if "lăng trụ" in low:
        is_quad = "abcd" in low or "tứ giác" in low
        verts = ["A", "B", "C", "D"] if is_quad else ["A", "B", "C"]
        top_verts = [f"{v}'" for v in verts]
        return {
            "domain": "solid_geometry",
            "title": "Lăng trụ đứng (Local Parser)",
            "problem_statement": text.strip(),
            "parameters": {"a": 2.4},
            "solid_kind": "prism",
            "base": {"type": "square" if is_quad else "equilateral_triangle", "vertices": verts, "side": "a"},
            "constraints": [
                {"type": "vertical_prism", "top_vertices": top_verts, "height": "a * 1.3"},
            ],
            "steps": [],
        }

    # 5. Default pyramid
    is_tri = "s.abc" in low and "s.abcd" not in low
    is_regular = "đều" in low
    base_type = "equilateral_triangle" if is_tri else "square"
    if "chữ nhật" in low:
        base_type = "rectangle"
    elif "bình hành" in low:
        base_type = "parallelogram"
    elif "thoi" in low:
        base_type = "rhombus"
    elif "thang" in low:
        base_type = "trapezoid"
    elif is_tri and "vuông" in low:
        base_type = "right_triangle"

    verts = ["A", "B", "C"] if is_tri else ["A", "B", "C", "D"]
    constraint: dict[str, Any] = (
        {"type": "regular_pyramid", "apex": "S", "height": "a * 1.3"}
        if is_regular
        else {"type": "perpendicular_to_plane", "segment": ["S", "A"], "plane": verts[:3], "length": "a * sqrt(2)"}
    )
    constraints: list[dict[str, Any]] = [constraint]
    if "trung điểm sc" in low:
        constraints.append({"type": "midpoint", "point": "M", "of": ["S", "C"]})
    if "trung điểm sb" in low:
        constraints.append({"type": "midpoint", "point": "N", "of": ["S", "B"]})

    return {
        "domain": "solid_geometry",
        "title": f"Hình chóp {'S.ABC' if is_tri else 'S.ABCD'} (Local Parser)",
        "problem_statement": text.strip(),
        "parameters": {"a": 2.4},
        "solid_kind": "pyramid",
        "base": {"type": base_type, "vertices": verts, "side": "a"},
        "constraints": constraints,
        "steps": [
            {
                "step_id": 1,
                "title": "Dựng mô hình từ bộ phân tích cục bộ",
                "explanation": "Đang chạy chế độ Local Parser. SymPy đã giải tọa độ 3D chính xác theo giả thiết nhận diện được.",
            }
        ],
    }
