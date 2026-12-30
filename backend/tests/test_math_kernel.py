"""Unit tests for Math3D Studio SymPy Math Kernel, safe expression parser, and presets."""

from __future__ import annotations

import math
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.math_kernel import MathKernelError, compile_dsl
from app.presets import PRESETS
from app.safe_expr import UnsafeExpressionError, parse_function_expr, parse_scalar_expr


def test_all_presets_compile_cleanly() -> None:
    assert len(PRESETS) >= 8
    for preset in PRESETS:
        scene = compile_dsl(preset.dsl)
        assert scene.domain == preset.domain
        assert scene.bounding_box.radius > 0


def test_pyramid_sa_perp_angle_is_45_degrees() -> None:
    preset = next(p for p in PRESETS if p.id == "pyramid-sa-perp-square")
    scene = compile_dsl(preset.dsl)
    angles = [a for a in scene.angles if a.points == ("M", "A", "O")]
    assert len(angles) >= 1
    assert math.isclose(angles[0].degrees, 45.0, abs_tol=0.1)


def test_calculus_revolution_sqrt_exact_volume() -> None:
    preset = next(p for p in PRESETS if p.id == "calc-revolution-sqrt")
    scene = compile_dsl(preset.dsl)
    assert scene.calculus is not None
    expected = 15.0 * math.pi / 2.0
    assert math.isclose(scene.calculus.numeric_value, expected, rel_tol=1e-4)


def test_calculus_washer_ring_exact_volume() -> None:
    preset = next(p for p in PRESETS if p.id == "calc-washer-ring")
    scene = compile_dsl(preset.dsl)
    assert scene.calculus is not None
    expected = 8.0 * math.pi / 3.0
    assert math.isclose(scene.calculus.numeric_value, expected, rel_tol=1e-4)


def test_safe_expr_blocks_injection() -> None:
    with pytest.raises(UnsafeExpressionError):
        parse_scalar_expr("__import__('os').system('echo hi')")
    with pytest.raises(UnsafeExpressionError):
        parse_function_expr("open('/etc/passwd')")
    with pytest.raises(UnsafeExpressionError):
        parse_scalar_expr("x + unknown_var", params={"a": 2.0})


def test_invalid_bounds_raise_math_kernel_error() -> None:
    bad_dsl = {
        "domain": "calculus_3d",
        "subtype": "solid_of_revolution",
        "bounds": {"a": 4, "b": 1},
        "functions": [{"id": "f1", "expr": "x"}],
    }
    with pytest.raises(MathKernelError):
        compile_dsl(bad_dsl)


def test_api_endpoints_work_without_ai_keys() -> None:
    client = TestClient(app)
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_status = client.get("/api/status")
    assert r_status.status_code == 200
    assert "providers" in r_status.json()

    r_presets = client.get("/api/presets")
    assert r_presets.status_code == 200
    assert len(r_presets.json()) >= 8

    r_solve = client.post(
        "/api/solve/text",
        json={"problem_text": "Tính thể tích khối tròn xoay y = sqrt(x), y = 0, x = 1, x = 4 quanh trục Ox", "use_cache": False},
    )
    assert r_solve.status_code == 200
    data = r_solve.json()
    assert data["scene"]["domain"] == "calculus_3d"
    assert math.isclose(data["scene"]["calculus"]["numeric_value"], 15 * math.pi / 2, rel_tol=1e-3)


def test_safe_expr_unicode_radicals_and_superscripts() -> None:
    a_val = 2.0
    assert math.isclose(float(parse_scalar_expr("a√2", {"a": a_val}).evalf()), 2.0 * math.sqrt(2.0), rel_tol=1e-6)
    assert math.isclose(float(parse_scalar_expr("a√3/2", {"a": a_val}).evalf()), math.sqrt(3.0), rel_tol=1e-6)

    for fn_str, x_val, expected in [
        ("√x", 4.0, 2.0),
        ("2√x", 9.0, 6.0),
        ("√((x+1)²+1)", 1.0, math.sqrt(5.0)),
        ("-√(x+1)", 3.0, -2.0),
    ]:
        sym, expr = parse_function_expr(fn_str, "x")
        got = float(expr.subs(sym, x_val).evalf())
        assert math.isclose(got, expected, rel_tol=1e-6), f"Failed for {fn_str}"


def test_local_parser_cone_cylinder_calculus_and_oxyz() -> None:
    from app.local_parser import parse_local_fallback

    cone_dsl = parse_local_fallback("Cho hình nón tròn xoay có đường sinh l = 2a và bán kính đáy r = a.")
    assert cone_dsl["domain"] == "solid_geometry"
    assert cone_dsl["solid_kind"] == "cone"
    assert compile_dsl(cone_dsl).domain == "solid_geometry"

    cyl_dsl = parse_local_fallback("Tính thể tích khối trụ tròn xoay có chiều cao 2a.")
    assert cyl_dsl["domain"] == "solid_geometry"
    assert cyl_dsl["solid_kind"] == "cylinder"
    assert compile_dsl(cyl_dsl).domain == "solid_geometry"

    calc_dsl = parse_local_fallback(
        "Tính diện tích hình phẳng giới hạn bởi y = x² - 2x và y = x trên đoạn [0; 3]."
    )
    assert calc_dsl["domain"] == "calculus_3d"
    assert calc_dsl["bounds"] == {"a": 0.0, "b": 3.0}
    assert [f["expr"] for f in calc_dsl["functions"]] == ["x^2 - 2x", "x"]
    calc_scene = compile_dsl(calc_dsl)
    assert calc_scene.calculus is not None
    assert calc_scene.calculus.numeric_value > 0

    sqrt_dsl = parse_local_fallback("Thể tích khối tròn xoay y = √x và y = 0, x = 1, x = 4 quanh trục Ox")
    assert compile_dsl(sqrt_dsl).calculus is not None

    oxyz_dsl = parse_local_fallback(
        "Trong không gian Oxyz, cho điểm A(1; 2; 3), mặt phẳng (P): x + 2y - 2z + 3 = 0 và mặt cầu (S) bán kính R = 3."
    )
    assert oxyz_dsl["domain"] == "oxyz"
    oxyz_scene = compile_dsl(oxyz_dsl)
    assert len(oxyz_scene.points) == 1
    assert len(oxyz_scene.oxyz_planes) == 1
    assert len(oxyz_scene.oxyz_spheres) == 1


def test_schema_coercions_and_kernel_guards() -> None:
    # Missing 'a', nullable lengths, triangle alias, string ratio, deferred constraint ordering
    dsl_solid = {
        "domain": "solid_geometry",
        "parameters": {},
        "solid_kind": "pyramid",
        "base": {"type": "triangle", "vertices": ["A", "B", "C"], "side": "a"},
        "constraints": [
            {"type": "perpendicular_to_plane", "segment": ["S", "H"], "plane": ["A", "B", "C"], "length": None},
            {"type": "section_plane", "name": "P", "vertices": ["A", "M", "H"]},
            {"type": "midpoint", "point": "H", "of": ["A", "C"]},
            {"type": "ratio_point", "point": "M", "of": ["S", "B"], "ratio": "1/3"},
        ],
    }
    scene = compile_dsl(dsl_solid)
    pt_ids = {p.id for p in scene.points}
    assert {"A", "B", "C", "H", "S", "M"}.issubset(pt_ids)
    assert any(f.is_section for f in scene.faces)

    # Non-positive cone/cylinder dimensions must raise MathKernelError
    with pytest.raises(MathKernelError):
        compile_dsl(
            {
                "domain": "solid_geometry",
                "solid_kind": "cone",
                "constraints": [{"type": "cone", "radius": 0, "height": 2}],
            }
        )
    with pytest.raises(MathKernelError):
        compile_dsl(
            {
                "domain": "solid_geometry",
                "solid_kind": "cylinder",
                "constraints": [{"type": "cylinder", "radius": 2, "height": -1}],
            }
        )

    # List bounds, lowercase 'ox', complex-valued sqrt(x - 1) on [0, 4]
    calc_complex = {
        "domain": "calculus_3d",
        "subtype": "area_between_curves",
        "axis": "ox",
        "bounds": [0, 4],
        "functions": [{"id": "f1", "expr": "sqrt(x - 1)"}],
    }
    scene_c = compile_dsl(calc_complex)
    assert scene_c.calculus is not None
    assert math.isfinite(scene_c.calculus.numeric_value)
    assert scene_c.calculus.numeric_value > 0


def test_nested_latex_sqrt_frac_and_real_domain_revolution() -> None:
    from app.local_parser import parse_local_fallback

    # 1. \sqrt{\frac{1}{2}} and nested braces in LaTeX
    val = float(parse_scalar_expr(r"\sqrt{\frac{1}{2}}").evalf())
    assert math.isclose(val, math.sqrt(0.5), rel_tol=1e-6)
    val2 = float(parse_scalar_expr(r"2\sqrt{\frac{1}{2}}").evalf())
    assert math.isclose(val2, math.sqrt(2.0), rel_tol=1e-6)
    sym, fn = parse_function_expr(r"\sqrt{\frac{x^{2}+1}{2}}", "x")
    assert math.isclose(float(fn.subs(sym, 1.0).evalf()), 1.0, rel_tol=1e-6)

    # 2. solid_of_revolution with sqrt(x - 1) on [0, 4] integrates real domain [1, 4] -> 9*pi/2
    rev_scene = compile_dsl(
        {
            "domain": "calculus_3d",
            "subtype": "solid_of_revolution",
            "bounds": {"a": 0, "b": 4},
            "functions": [{"id": "f1", "expr": "sqrt(x - 1)"}],
        }
    )
    assert rev_scene.calculus is not None
    assert math.isclose(rev_scene.calculus.numeric_value, 4.5 * math.pi, rel_tol=1e-2)

    # 3. Pyramid + circumsphere must stay solid_geometry (not Oxyz), and "diện tích" + y= goes to calculus_3d
    pyr_sphere = parse_local_fallback(
        "Cho hình chóp S.ABCD có SA vuông góc với đáy. Tính bán kính mặt cầu ngoại tiếp hình chóp S.ABCD."
    )
    assert pyr_sphere["domain"] == "solid_geometry"
    assert compile_dsl(pyr_sphere).domain == "solid_geometry"

    area_dsl = parse_local_fallback("Tính diện tích giới hạn bởi y = x^2 và y = x trên đoạn [0; 1].")
    assert area_dsl["domain"] == "calculus_3d"
    assert area_dsl["subtype"] == "area_between_curves"
    assert compile_dsl(area_dsl).calculus is not None
