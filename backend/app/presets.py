"""Curated library of classic Vietnamese THPT Math 3D problems (works 100% offline)."""

from __future__ import annotations

from app.schemas import PresetSummary

PRESETS: list[PresetSummary] = [
    PresetSummary(
        id="pyramid-sa-perp-square",
        title="Chóp S.ABCD có SA ⊥ (ABCD)",
        domain="solid_geometry",
        grade="Lớp 11",
        category="Góc đường thẳng & mặt phẳng",
        problem_statement=(
            "Cho hình chóp $S.ABCD$ có đáy $ABCD$ là hình vuông cạnh $a$, $SA \\perp (ABCD)$ "
            "và $SA = a\\sqrt{2}$. Gọi $M$ là trung điểm $SC$. Tính góc giữa $AM$ và $(ABCD)$."
        ),
        dsl={
            "domain": "solid_geometry",
            "title": "Chóp $S.ABCD$ có $SA \\perp (ABCD)$",
            "problem_statement": "Cho hình chóp $S.ABCD$ có đáy $ABCD$ là hình vuông cạnh $a$, $SA \\perp (ABCD)$ và $SA = a\\sqrt{2}$. Gọi $M$ là trung điểm $SC$. Tính góc giữa $AM$ và $(ABCD)$.",
            "parameters": {"a": 2.4},
            "solid_kind": "pyramid",
            "base": {"type": "square", "vertices": ["A", "B", "C", "D"], "side": "a"},
            "constraints": [
                {"type": "perpendicular_to_plane", "segment": ["S", "A"], "plane": ["A", "B", "C"], "length": "a * sqrt(2)"},
                {"type": "midpoint", "point": "M", "of": ["S", "C"]},
            ],
            "steps": [
                {
                    "step_id": 1,
                    "title": "Xác định hình chiếu của M lên đáy",
                    "explanation": "Gọi $O$ là tâm hình vuông $ABCD$ (trung điểm $AC$). Vì $MO$ là đường trung bình $\\triangle SAC$ nên $MO \\parallel SA \\Rightarrow MO \\perp (ABCD)$.",
                    "construct": [
                        {"type": "midpoint", "point": "O", "of": ["A", "C"]},
                    ],
                    "highlights": [
                        {"type": "segment", "from": "A", "to": "C", "style": "dashed", "color": "#94a3b8"},
                        {"type": "segment", "from": "B", "to": "D", "style": "dashed", "color": "#94a3b8"},
                        {"type": "segment", "from": "M", "to": "O", "style": "dashed", "color": "#ef4444"},
                    ],
                    "target_plane": ["A", "B", "C", "D"],
                },
                {
                    "step_id": 2,
                    "title": "Xác định góc giữa AM và (ABCD)",
                    "explanation": "Hình chiếu vuông góc của $AM$ lên $(ABCD)$ là $AO$. Do đó $\\widehat{(AM, (ABCD))} = \\widehat{MAO}$.",
                    "highlights": [
                        {"type": "segment", "from": "A", "to": "M", "style": "solid", "color": "#f59e0b"},
                        {"type": "segment", "from": "A", "to": "O", "style": "dashed", "color": "#38bdf8"},
                        {"type": "angle", "points": ["M", "A", "O"], "color": "#f59e0b"},
                    ],
                },
                {
                    "step_id": 3,
                    "title": "Tính số đo góc",
                    "explanation": "Ta có $MO = \\frac{1}{2}SA = \\frac{a\\sqrt{2}}{2}$ và $AO = \\frac{1}{2}AC = \\frac{a\\sqrt{2}}{2}$. Suy ra $\\tan \\widehat{MAO} = \\frac{MO}{AO} = 1 \\Rightarrow \\widehat{MAO} = 45^\\circ$.",
                    "highlights": [
                        {"type": "angle", "points": ["M", "A", "O"], "color": "#10b981", "label": "45.0°"},
                    ],
                },
            ],
        },
    ),
    PresetSummary(
        id="regular-pyramid-sabcd",
        title="Chóp tứ giác đều S.ABCD",
        domain="solid_geometry",
        grade="Lớp 11",
        category="Góc cạnh bên & đáy",
        problem_statement=(
            "Cho hình chóp tứ giác đều S.ABCD có cạnh đáy bằng a, chiều cao SO = a√3/2. "
            "Xác định góc giữa cạnh bên SC và mặt phẳng đáy (ABCD)."
        ),
        dsl={
            "domain": "solid_geometry",
            "title": "Chóp tứ giác đều S.ABCD",
            "problem_statement": "Cho hình chóp tứ giác đều S.ABCD có cạnh đáy bằng a, chiều cao SO = a√3/2. Xác định góc giữa SC và mặt phẳng đáy (ABCD).",
            "parameters": {"a": 2.4},
            "solid_kind": "pyramid",
            "base": {"type": "square", "vertices": ["A", "B", "C", "D"], "side": "a"},
            "constraints": [
                {"type": "regular_pyramid", "apex": "S", "height": "a * sqrt(3) / 2"},
            ],
            "steps": [
                {
                    "step_id": 1,
                    "title": "Nối hai đường chéo đáy",
                    "explanation": "Vì $S.ABCD$ là chóp đều nên chân đường cao $O$ là giao điểm hai đường chéo $AC$ và $BD$.",
                    "highlights": [
                        {"type": "segment", "from": "A", "to": "C", "style": "dashed", "color": "#94a3b8"},
                        {"type": "segment", "from": "B", "to": "D", "style": "dashed", "color": "#94a3b8"},
                        {"type": "segment", "from": "S", "to": "O", "style": "dashed", "color": "#ef4444"},
                    ],
                },
                {
                    "step_id": 2,
                    "title": "Xác định góc ∠SCO",
                    "explanation": "Vì $SO \\perp (ABCD)$ nên hình chiếu của $SC$ lên $(ABCD)$ là $OC$. Góc cần tìm là $\\widehat{SCO}$.",
                    "highlights": [
                        {"type": "segment", "from": "S", "to": "C", "style": "solid", "color": "#f59e0b"},
                        {"type": "segment", "from": "O", "to": "C", "style": "dashed", "color": "#38bdf8"},
                        {"type": "angle", "points": ["S", "C", "O"], "color": "#f59e0b"},
                    ],
                },
            ],
        },
    ),
    PresetSummary(
        id="vertical-prism-abc",
        title="Lăng trụ đứng tam giác ABC.A'B'C'",
        domain="solid_geometry",
        grade="Lớp 11",
        category="Thể tích & thiết diện",
        problem_statement=(
            "Cho hình lăng trụ đứng ABC.A'B'C' có đáy là tam giác đều cạnh a, chiều cao AA' = a√2. "
            "Xác định thiết diện qua A', B, C."
        ),
        dsl={
            "domain": "solid_geometry",
            "title": "Lăng trụ đứng ABC.A'B'C'",
            "problem_statement": "Cho hình lăng trụ đứng ABC.A'B'C' có đáy ABC là tam giác đều cạnh a, chiều cao AA' = a√2. Xét mặt phẳng cắt (A'BC).",
            "parameters": {"a": 2.4},
            "solid_kind": "prism",
            "base": {"type": "equilateral_triangle", "vertices": ["A", "B", "C"], "side": "a"},
            "constraints": [
                {"type": "vertical_prism", "top_vertices": ["A'", "B'", "C'"], "height": "a * sqrt(2)"},
                {"type": "section_plane", "name": "A'BC", "vertices": ["A'", "B", "C"], "color": "#f59e0b", "opacity": 0.28},
            ],
            "steps": [
                {
                    "step_id": 1,
                    "title": "Nhận diện mặt phẳng (A'BC)",
                    "explanation": "Mặt phẳng $(A'BC)$ chia khối lăng trụ thành khối chóp $A'.ABC$ và khối chóp tứ giác $A'.BCC'B'$.",
                    "highlights": [
                        {"type": "segment", "from": "A'", "to": "B", "style": "solid", "color": "#f59e0b"},
                        {"type": "segment", "from": "A'", "to": "C", "style": "solid", "color": "#f59e0b"},
                    ],
                },
                {
                    "step_id": 2,
                    "title": "Đường cao của tam giác cân A'BC",
                    "explanation": "Gọi $M$ là trung điểm $BC$. Khi đó $A'M \\perp BC$ và $AM \\perp BC$, nên góc giữa $(A'BC)$ và $(ABC)$ là $\\widehat{A'MA}$.",
                    "construct": [
                        {"type": "midpoint", "point": "M", "of": ["B", "C"]},
                    ],
                    "highlights": [
                        {"type": "segment", "from": "A'", "to": "M", "style": "solid", "color": "#ef4444"},
                        {"type": "segment", "from": "A", "to": "M", "style": "dashed", "color": "#38bdf8"},
                        {"type": "angle", "points": ["A'", "M", "A"], "color": "#10b981"},
                    ],
                },
            ],
        },
    ),
    PresetSummary(
        id="cone-classic",
        title="Hình nón tròn xoay",
        domain="solid_geometry",
        grade="Lớp 12",
        category="Khối tròn xoay",
        problem_statement=(
            "Cho hình nón có bán kính đáy r = a và chiều cao h = a√3. "
            "Tính độ dài đường sinh, diện tích xung quanh và thể tích khối nón."
        ),
        dsl={
            "domain": "solid_geometry",
            "title": "Hình nón tròn xoay",
            "problem_statement": "Cho hình nón có bán kính đáy r = a, chiều cao h = a√3. Tính đường sinh l, diện tích xung quanh và thể tích.",
            "parameters": {"a": 1.6},
            "solid_kind": "cone",
            "constraints": [
                {"type": "cone", "apex": "S", "center": "O", "radius": "a", "height": "a * sqrt(3)"},
            ],
            "steps": [
                {
                    "step_id": 1,
                    "title": "Tính đường sinh l",
                    "explanation": "Trong tam giác vuông $SOA$: $l = SA = \\sqrt{SO^2 + OA^2} = \\sqrt{3a^2 + a^2} = 2a$.",
                    "highlights": [
                        {"type": "angle", "points": ["S", "A", "O"], "color": "#f59e0b"},
                    ],
                },
                {
                    "step_id": 2,
                    "title": "Thể tích & diện tích xung quanh",
                    "explanation": "$S_{xq} = \\pi r l = 2\\pi a^2$ và $V = \\frac{1}{3}\\pi r^2 h = \\frac{\\pi a^3\\sqrt{3}}{3}$.",
                },
            ],
        },
    ),
    PresetSummary(
        id="calc-revolution-sqrt",
        title="Khối tròn xoay y = √x quanh Ox",
        domain="calculus_3d",
        grade="Lớp 12",
        category="Thể tích khối tròn xoay",
        problem_statement=(
            "Tính thể tích khối tròn xoay khi quay hình phẳng giới hạn bởi "
            "$y = \\sqrt{x}$, $y = 0$, $x = 1$, $x = 4$ quanh trục $Ox$."
        ),
        dsl={
            "domain": "calculus_3d",
            "title": "Khối tròn xoay $y = \\sqrt{x}$ quanh $Ox$",
            "problem_statement": "Tính thể tích khối tròn xoay khi quay hình phẳng giới hạn bởi $y = \\sqrt{x}$, $y = 0$, $x = 1$, $x = 4$ quanh trục $Ox$.",
            "subtype": "solid_of_revolution",
            "axis": "Ox",
            "bounds": {"a": 1, "b": 4},
            "functions": [
                {"id": "f1", "expr": "sqrt(x)", "label": "y = \\sqrt{x}", "color": "#38bdf8"},
                {"id": "f2", "expr": "0", "label": "y = 0", "color": "#94a3b8"},
            ],
            "visualization": {
                "default_slices": 24,
                "allow_riemann_slider": True,
                "revolution_angle_deg": 360,
            },
            "steps": [
                {
                    "step_id": 1,
                    "title": "Thiết lập công thức tích phân",
                    "explanation": "Áp dụng công thức thể tích khối tròn xoay quanh $Ox$: $V = \\pi \\int_{1}^{4} (\\sqrt{x})^2\\,dx = \\pi \\int_{1}^{4} x\\,dx$.",
                },
                {
                    "step_id": 2,
                    "title": "Tính nguyên hàm và kết quả",
                    "explanation": "$V = \\pi \\left[ \\frac{x^2}{2} \\right]_1^4 = \\pi \\left(8 - \\frac{1}{2}\\right) = \\frac{15\\pi}{2} \\approx 23.5619$.",
                },
            ],
        },
    ),
    PresetSummary(
        id="calc-washer-ring",
        title="Khối vành khăn giữa y = √x và y = x/2",
        domain="calculus_3d",
        grade="Lớp 12",
        category="Thể tích vành khăn",
        problem_statement=(
            "Tính thể tích khối tròn xoay sinh bởi miền phẳng giới hạn bởi "
            "$y = \\sqrt{x}$ và $y = \\frac{x}{2}$ trên đoạn $[0; 4]$ khi quay quanh trục $Ox$."
        ),
        dsl={
            "domain": "calculus_3d",
            "title": "Khối vành khăn giữa $y = \\sqrt{x}$ và $y = \\frac{x}{2}$",
            "problem_statement": "Tính thể tích khối tròn xoay tạo bởi miền giới hạn bởi $y = \\sqrt{x}$ và $y = \\frac{x}{2}$ trên $[0; 4]$ quay quanh $Ox$.",
            "subtype": "solid_of_revolution",
            "axis": "Ox",
            "bounds": {"a": 0, "b": 4},
            "functions": [
                {"id": "f1", "expr": "sqrt(x)", "label": "y = \\sqrt{x}", "color": "#22d3ee"},
                {"id": "f2", "expr": "x/2", "label": "y = \\frac{x}{2}", "color": "#f59e0b"},
            ],
            "visualization": {
                "default_slices": 28,
                "allow_riemann_slider": True,
                "revolution_angle_deg": 360,
            },
            "steps": [
                {
                    "step_id": 1,
                    "title": "Xác định giao điểm & công thức vành khăn",
                    "explanation": "Hai đường cắt nhau tại $x = 0$ và $x = 4$. Công thức: $V = \\pi \\int_{0}^{4} \\left| (\\sqrt{x})^2 - \\left(\\frac{x}{2}\\right)^2 \\right|\\,dx$.",
                },
                {
                    "step_id": 2,
                    "title": "Tính kết quả chính xác",
                    "explanation": "$V = \\pi \\int_{0}^{4} \\left(x - \\frac{x^2}{4}\\right)\\,dx = \\pi \\left(8 - \\frac{16}{3}\\right) = \\frac{8\\pi}{3} \\approx 8.3776$.",
                },
            ],
        },
    ),
    PresetSummary(
        id="calc-area-parabola",
        title="Diện tích giữa y = 4 - x² và y = x",
        domain="calculus_3d",
        grade="Lớp 12",
        category="Diện tích hình phẳng",
        problem_statement=(
            "Tính diện tích hình phẳng giới hạn bởi đường cong $y = 4 - x^2$ và đường thẳng $y = x$ "
            "trên đoạn $[-2; 1.56]$."
        ),
        dsl={
            "domain": "calculus_3d",
            "title": "Diện tích giữa $y = 4 - x^2$ và $y = x$",
            "problem_statement": "Tính diện tích hình phẳng giới hạn bởi $y = 4 - x^2$ và $y = x$ trên đoạn $[-2; 1.56]$.",
            "subtype": "area_between_curves",
            "axis": "Ox",
            "bounds": {"a": -2, "b": 1.56},
            "functions": [
                {"id": "f1", "expr": "4 - x^2", "label": "y = 4 - x^2", "color": "#38bdf8"},
                {"id": "f2", "expr": "x", "label": "y = x", "color": "#f59e0b"},
            ],
            "visualization": {
                "default_slices": 24,
                "allow_riemann_slider": True,
                "revolution_angle_deg": 0,
            },
            "steps": [
                {
                    "step_id": 1,
                    "title": "Biểu thức diện tích",
                    "explanation": "Diện tích hình phẳng được tính bởi $S = \\int_{a}^{b} |(4 - x^2) - x|\\,dx$. Kéo thanh trượt $S(x)$ để quan sát độ cao hình phẳng theo $x$.",
                },
            ],
        },
    ),
    PresetSummary(
        id="oxyz-plane-sphere",
        title="Mặt phẳng (P) & Mặt cầu (S) trong Oxyz",
        domain="oxyz",
        grade="Lớp 12",
        category="Hình học giải tích Oxyz",
        problem_statement=(
            "Trong không gian Oxyz, cho mặt cầu (S) tâm I(1; -1; 2) bán kính R = 3 "
            "và mặt phẳng (P): x + 2y + 2z - 3 = 0. Cho điểm A(2; 1; 4). Tính khoảng cách từ A và I đến (P)."
        ),
        dsl={
            "domain": "oxyz",
            "title": "Mặt phẳng (P) & Mặt cầu (S) trong Oxyz",
            "problem_statement": "Cho mặt cầu (S) tâm I(1; -1; 2) bán kính R = 3 và mặt phẳng (P): x + 2y + 2z - 3 = 0. Điểm A(2; 1; 4).",
            "points": [
                {"name": "I", "coords": [1, -1, 2], "color": "#38bdf8"},
                {"name": "A", "coords": [2, 1, 4], "color": "#f59e0b"},
            ],
            "planes": [
                {"name": "P", "a": 1, "b": 2, "c": 2, "d": -3, "color": "#22d3ee", "opacity": 0.28},
            ],
            "lines": [
                {"name": "d", "point": [1, -1, 2], "direction": [1, 2, 2], "color": "#ef4444"},
            ],
            "spheres": [
                {"name": "S", "center": [1, -1, 2], "radius": 3.0, "color": "#60a5fa", "opacity": 0.16},
            ],
            "steps": [
                {
                    "step_id": 1,
                    "title": "Tính khoảng cách từ tâm I đến (P)",
                    "explanation": "$d(I, (P)) = \\frac{|1(1) + 2(-1) + 2(2) - 3|}{\\sqrt{1^2 + 2^2 + 2^2}} = \\frac{|0|}{3} = 0$. Tâm $I$ nằm trên mặt phẳng $(P)$ nên giao tuyến là đường tròn lớn bán kính $R = 3$.",
                },
            ],
        },
    ),
]


def get_preset_by_id(preset_id: str) -> PresetSummary | None:
    for p in PRESETS:
        if p.id == preset_id:
            return p
    return None
