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
