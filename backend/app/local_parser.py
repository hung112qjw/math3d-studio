"""Lightweight offline rule-based parser for common Vietnamese THPT math prompts.

Acts as a graceful local fallback when no AI API key (Gemini/Groq/OpenRouter) is configured yet.
"""

from __future__ import annotations

import re
from typing import Any


def parse_local_fallback(text: str) -> dict[str, Any]:
    low = text.lower()

    # 1. Calculus: solid of revolution or area
    if any(k in low for k in ("tròn xoay", "quanh ox", "quanh trục ox", "tích phân", "diện tích hình phẳng")):
        is_area = "diện tích" in low and "tròn xoay" not in low
        funcs = re.findall(r"y\s*=\s*([^\n,;]+)", text, flags=re.IGNORECASE)
        clean_fns: list[str] = []
        for f in funcs:
            f_clean = (
                f.strip()
                .replace("√", "sqrt")
                .replace("²", "^2")
                .replace("³", "^3")
                .replace("−", "-")
                .rstrip(".")
            )
            if f_clean and len(clean_fns) < 2:
                clean_fns.append(f_clean)
        if not clean_fns:
            clean_fns = ["sqrt(x)", "0"]

        x_bounds = re.findall(r"x\s*=\s*(-?\d+(?:\.\d+)?)", text, flags=re.IGNORECASE)
        a_val = float(x_bounds[0]) if len(x_bounds) >= 1 else 0.0
        b_val = float(x_bounds[1]) if len(x_bounds) >= 2 else (a_val + 4.0)
        if b_val <= a_val:
            a_val, b_val = b_val, a_val + 1.0

        fn_specs = [
            {"id": f"f{i+1}", "expr": expr, "label": f"y = {expr}", "color": "#38bdf8" if i == 0 else "#f59e0b"}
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
                    "title": "Phân tích cục bộ (Chưa bật AI Key)",
                    "explanation": f"Hệ thống nhận diện hàm số {', '.join('$y=' + f['expr'] + '$' for f in fn_specs)} trên đoạn $[{a_val:g}; {b_val:g}]$ và giải tích phân chính xác bằng SymPy.",
                }
            ],
        }

    # 2. Cone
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

    # 3. Cylinder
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
                "explanation": "Đang chạy chế độ Local (chưa cấu hình Gemini/Groq/OpenRouter API Key). SymPy đã giải tọa độ 3D chính xác theo giả thiết nhận diện được.",
            }
        ],
    }
