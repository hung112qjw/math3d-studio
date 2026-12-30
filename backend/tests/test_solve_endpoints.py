"""Endpoint, router, cache resilience, and OCR tests using monkeypatch/mocked httpx."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main as app_main
from app.ai_router import AIGatewayRouter, _extract_gemini_text, _extract_json_object, sanitize_error
from app.cache import MathCache, hash_problem_text
from app.config import Settings


def _valid_pyramid_dsl() -> dict[str, Any]:
    return {
        "domain": "solid_geometry",
        "title": "Chóp S.ABCD",
        "parameters": {"a": 2.0},
        "solid_kind": "pyramid",
        "base": {"type": "square", "vertices": ["A", "B", "C", "D"], "side": "a"},
        "constraints": [
            {"type": "perpendicular_to_plane", "segment": ["S", "A"], "plane": ["A", "B", "C"], "length": "a"},
        ],
        "steps": [],
    }


def _make_settings(tmp_path: Path, **overrides: Any) -> Settings:
    cfg: dict[str, Any] = {
        "_env_file": None,  # never read workspace .env in tests
        "sqlite_cache_path": str(tmp_path / "test_cache.db"),
        "gemini_api_key": "",
        "groq_api_key": "",
        "openrouter_api_key": "",
        "upstash_redis_rest_url": "",
        "upstash_redis_rest_token": "",
    }
    cfg.update(overrides)
    return Settings(**cfg)


@pytest.fixture()
def isolated_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    test_settings = _make_settings(tmp_path)
    test_cache = MathCache(test_settings)
    test_router = AIGatewayRouter(test_settings)
    monkeypatch.setattr(app_main, "settings", test_settings)
    monkeypatch.setattr(app_main, "cache", test_cache)
    monkeypatch.setattr(app_main, "ai_router", test_router)
    return TestClient(app_main.app)


def test_corrupted_sqlite_cache_fails_soft(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    test_settings = _make_settings(tmp_path)
    test_cache = MathCache(test_settings)
    monkeypatch.setattr(app_main, "settings", test_settings)
    monkeypatch.setattr(app_main, "cache", test_cache)
    monkeypatch.setattr(app_main, "ai_router", AIGatewayRouter(test_settings))

    prompt = "Cho hình chóp S.ABCD có SA ⊥ (ABCD), đáy là hình vuông cạnh a."
    key = hash_problem_text(prompt)
    with sqlite3.connect(test_settings.resolved_cache_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO dsl_cache (cache_key, dsl_json, provider, created_at) VALUES (?, ?, ?, ?)",
            (key, "{{{corrupted-json", "gemini", 1.0),
        )
        conn.commit()

    client = TestClient(app_main.app)
    res = client.post("/api/solve/text", json={"problem_text": prompt, "use_cache": True})
    assert res.status_code == 200
    assert res.json()["source"] == "local_parser"


def test_solve_text_whitespace_and_unicode_symbols(isolated_app: TestClient) -> None:
    bad = isolated_app.post("/api/solve/text", json={"problem_text": "   ", "use_cache": False})
    assert bad.status_code == 422

    res_calc = isolated_app.post(
        "/api/solve/text",
        json={"problem_text": "Tính thể tích khối tròn xoay y = √x, y = 0, x = 1, x = 4 quanh Ox", "use_cache": False},
    )
    assert res_calc.status_code == 200
    assert res_calc.json()["scene"]["domain"] == "calculus_3d"

    res_geom = isolated_app.post(
        "/api/solve/text",
        json={
            "problem_text": "Cho chóp S.ABCD có SA ⊥ (ABCD), AB ∥ CD, √((x+1)²+1) và ∠SAO = 60°",
            "use_cache": False,
        },
    )
    assert res_geom.status_code == 200
    assert res_geom.json()["scene"]["domain"] == "solid_geometry"


def test_solve_text_ai_retry_exhaustion_truthful_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret_key = "AIzaTestFakeSecretKey123456"
    test_settings = _make_settings(tmp_path, gemini_api_key=secret_key, max_ai_retries=1)
    test_cache = MathCache(test_settings)
    test_router = AIGatewayRouter(test_settings)

    calls: list[dict[str, Any]] = []

    async def fake_generate_dsl(
        problem_text: str,
        previous_error: str | None = None,
        previous_dsl: dict[str, Any] | None = None,
        deadline: float | None = None,
    ) -> tuple[dict[str, Any], str]:
        calls.append({"previous_error": previous_error, "previous_dsl": previous_dsl})
        # Always return invalid DSL that leaks secret in a field to verify scrubbing too
        return {
            "domain": "calculus_3d",
            "subtype": "solid_of_revolution",
            "bounds": {"a": 5, "b": 1},
            "functions": [{"id": "f1", "expr": f"x # {secret_key}"}],
        }, "gemini"

    monkeypatch.setattr(test_router, "generate_dsl", fake_generate_dsl)
    monkeypatch.setattr(app_main, "settings", test_settings)
    monkeypatch.setattr(app_main, "cache", test_cache)
    monkeypatch.setattr(app_main, "ai_router", test_router)

    client = TestClient(app_main.app)
    res = client.post(
        "/api/solve/text",
        json={"problem_text": "Cho hình chóp S.ABCD có SA vuông góc đáy.", "use_cache": False},
    )
    assert res.status_code == 200
    body = res.json()
    assert len(calls) == 2
    assert calls[1]["previous_error"] is not None
    assert body["source"] == "local_parser"
    assert body["ai_retries"] == 2
    assert body["warning"] is not None
    assert "Chưa cấu hình API key" not in body["warning"]
    assert secret_key not in body["warning"]


def test_gemini_fallback_chain_and_response_extraction(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret_key = "AIzaSecretUnitTest987654"
    test_settings = _make_settings(
        tmp_path,
        gemini_api_key=secret_key,
        gemini_model="gemini-3.5-flash-lite",
        total_ai_budget_sec=45,
    )
    router = AIGatewayRouter(test_settings)

    seen_urls: list[str] = []
    seen_headers: list[dict[str, str]] = []

    class FakeAsyncClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> "FakeAsyncClient":
            return self

        async def __aexit__(self, *args: Any) -> None:
            return None

        async def post(
            self, url: str, headers: dict[str, str] | None = None, json: dict[str, Any] | None = None
        ) -> httpx.Response:
            seen_urls.append(url)
            seen_headers.append(headers or {})
            req = httpx.Request("POST", url)
            if "gemini-3.5-flash-lite" in url:
                return httpx.Response(503, text='{"error":{"message":"overloaded"}}', request=req)
            if "gemini-3.5-flash:" in url:
                payload = {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {"thought": True, "text": "internal reasoning"},
                                    {"text": f"[{json_dumps_pyramid()}]"},
                                ]
                            }
                        }
                    ]
                }
                return httpx.Response(200, json=payload, request=req)
            return httpx.Response(500, text="unexpected", request=req)

    def json_dumps_pyramid() -> str:
        return json.dumps(_valid_pyramid_dsl())

    async def no_sleep(_: float) -> None:
        return None

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    monkeypatch.setattr("app.ai_router.asyncio.sleep", no_sleep)

    import asyncio

    dsl, provider = asyncio.run(router.generate_dsl("Cho chóp S.ABCD"))
    assert provider == "gemini"
    assert dsl["domain"] == "solid_geometry"
    assert len(seen_urls) == 2
    assert "gemini-3.5-flash-lite" in seen_urls[0]
    assert "gemini-3.5-flash:" in seen_urls[1]
    assert all("?key=" not in u for u in seen_urls)
    assert all(h.get("x-goog-api-key") == secret_key for h in seen_headers)

    # Verify helper edge cases
    assert _extract_json_object('```json\n[{"domain": "oxyz"}]\n```') == {"domain": "oxyz"}
    with pytest.raises(RuntimeError, match="blockReason"):
        _extract_gemini_text({"promptFeedback": {"blockReason": "SAFETY"}})
    scrubbed = sanitize_error(f"Bearer tok_123 {secret_key}", test_settings)
    assert secret_key not in scrubbed
    assert "tok_123" not in scrubbed


def test_solve_image_validation_retry_and_error_sanitization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret_key = "AIzaImageTestSecret555"
    test_settings = _make_settings(tmp_path, gemini_api_key=secret_key, max_ai_retries=1)
    test_cache = MathCache(test_settings)
    test_router = AIGatewayRouter(test_settings)

    monkeypatch.setattr(app_main, "settings", test_settings)
    monkeypatch.setattr(app_main, "cache", test_cache)
    monkeypatch.setattr(app_main, "ai_router", test_router)

    client = TestClient(app_main.app)
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"0" * 64

    # 1. Empty upload -> 400
    r_empty = client.post("/api/solve/image", files={"file": ("empty.png", b"", "image/png")})
    assert r_empty.status_code == 400

    # 2. Oversized > 8MB -> 413
    r_big = client.post(
        "/api/solve/image",
        files={"file": ("big.png", b"\x89PNG\r\n\x1a\n" + b"x" * (8 * 1024 * 1024 + 1), "image/png")},
    )
    assert r_big.status_code == 413

    # 3. Non-image -> 400
    r_txt = client.post("/api/solve/image", files={"file": ("notes.txt", b"hello world", "text/plain")})
    assert r_txt.status_code == 400

    # 4. application/octet-stream PNG magic bytes + OCR self-correction retry
    attempt_log: list[dict[str, Any]] = []

    async def fake_ocr(
        image_bytes: bytes,
        image_mime: str,
        extra_note: str = "",
        previous_error: str | None = None,
        previous_dsl: dict[str, Any] | None = None,
        deadline: float | None = None,
    ) -> tuple[dict[str, Any], str]:
        attempt_log.append({"mime": image_mime, "prev_err": previous_error})
        if len(attempt_log) == 1:
            raise ValueError("AI response did not contain a valid JSON object.")
        return _valid_pyramid_dsl(), "gemini"

    monkeypatch.setattr(test_router, "generate_dsl_from_image", fake_ocr)
    r_ok = client.post(
        "/api/solve/image",
        files={"file": ("scan.bin", png_bytes, "application/octet-stream")},
        data={"note": "Hình chóp"},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["ai_retries"] == 1
    assert attempt_log[0]["mime"] == "image/png"
    assert attempt_log[1]["prev_err"] is not None

    # 5. Gemini HTTP 400 corrupt image -> clean Vietnamese 400
    from app.ai_router import GeminiBadRequestError

    async def fake_bad_image(*args: Any, **kwargs: Any) -> tuple[dict[str, Any], str]:
        raise GeminiBadRequestError(f"HTTP 400 raw {secret_key}")

    monkeypatch.setattr(test_router, "generate_dsl_from_image", fake_bad_image)
    r_corrupt = client.post("/api/solve/image", files={"file": ("bad.jpg", png_bytes, "image/jpg")})
    assert r_corrupt.status_code == 400
    assert secret_key not in r_corrupt.json()["detail"]

    # 6. Upstream 502 never leaks secrets
    async def fake_upstream_err(*args: Any, **kwargs: Any) -> tuple[dict[str, Any], str]:
        raise RuntimeError(f"upstream failed with Bearer topsecret and {secret_key}")

    monkeypatch.setattr(test_router, "generate_dsl_from_image", fake_upstream_err)
    r_502 = client.post("/api/solve/image", files={"file": ("ok.png", png_bytes, "image/png")})
    assert r_502.status_code == 502
    assert secret_key not in r_502.json()["detail"]
    assert "topsecret" not in r_502.json()["detail"]


def test_ai_budget_deadline_and_local_fallback_422_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio
    import time

    test_settings = _make_settings(tmp_path, gemini_api_key="AIzaBudgetKey123", total_ai_budget_sec=1)
    router = AIGatewayRouter(test_settings)
    expired_deadline = time.monotonic() - 1.0
    with pytest.raises(RuntimeError, match="45s"):
        asyncio.run(router.generate_dsl("Cho chóp S.ABCD", deadline=expired_deadline))

    # Guard compile_dsl(local_dsl) -> 422 instead of 500 if local parser output fails compilation
    test_cache = MathCache(test_settings)
    monkeypatch.setattr(app_main, "settings", _make_settings(tmp_path))
    monkeypatch.setattr(app_main, "cache", test_cache)
    monkeypatch.setattr(app_main, "ai_router", AIGatewayRouter(_make_settings(tmp_path)))
    monkeypatch.setattr(app_main, "parse_local_fallback", lambda _t: {"domain": "invalid_domain"})

    client = TestClient(app_main.app)
    r_422 = client.post("/api/solve/text", json={"problem_text": "Đề bài bất kỳ hợp lệ", "use_cache": False})
    assert r_422.status_code == 422


def test_solve_text_retries_on_malformed_json_and_masks_raw_503_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret_key = "AIzaChallengerSecret777"
    test_settings = _make_settings(tmp_path, gemini_api_key=secret_key, max_ai_retries=2)
    test_cache = MathCache(test_settings)
    test_router = AIGatewayRouter(test_settings)

    prompts_seen: list[str] = []

    async def fake_call_gemini(
        prompt: str,
        image_bytes: bytes | None = None,
        image_mime: str = "image/jpeg",
        deadline: float | None = None,
    ) -> dict[str, Any]:
        prompts_seen.append(prompt)
        if len(prompts_seen) == 1:
            return _extract_json_object("not-json-at-all")
        return _valid_pyramid_dsl()

    monkeypatch.setattr(test_router, "_call_gemini", fake_call_gemini)
    monkeypatch.setattr(app_main, "settings", test_settings)
    monkeypatch.setattr(app_main, "cache", test_cache)
    monkeypatch.setattr(app_main, "ai_router", test_router)

    client = TestClient(app_main.app)
    r_retry = client.post(
        "/api/solve/text",
        json={"problem_text": "Cho hình chóp S.ABCD có SA vuông góc với đáy.", "use_cache": False},
    )
    assert r_retry.status_code == 200
    body = r_retry.json()
    assert body["source"] == "gemini"
    assert body["ai_retries"] == 1
    assert len(prompts_seen) == 2
    assert "SymPy/Pydantic" in prompts_seen[1]

    # Raw upstream Gemini 503 JSON must never leak into solve_image 502 or solve_text warning
    raw_503 = (
        f'HTTP 503 (gemini-3.6-flash): {{\n  "error": {{\n    "code": 503,\n'
        f'    "message": "This model is currently experiencing high demand. key={secret_key}",\n'
        f'    "status": "UNAVAILABLE"\n  }}\n}}'
    )

    async def fake_503(*args: Any, **kwargs: Any) -> tuple[dict[str, Any], str]:
        raise RuntimeError(raw_503)

    monkeypatch.setattr(test_router, "generate_dsl_from_image", fake_503)
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    r_img = client.post("/api/solve/image", files={"file": ("test.png", png_bytes, "image/png")})
    assert r_img.status_code == 502
    detail = r_img.json()["detail"]
    assert "{" not in detail
    assert "UNAVAILABLE" not in detail
    assert secret_key not in detail
    assert "quá tải" in detail

    monkeypatch.setattr(test_router, "generate_dsl", fake_503)
    r_txt = client.post(
        "/api/solve/text",
        json={"problem_text": "Cho hình chóp S.ABCD có đáy là hình vuông.", "use_cache": False},
    )
    assert r_txt.status_code == 200
    warn = r_txt.json()["warning"] or ""
    assert "{" not in warn
    assert "UNAVAILABLE" not in warn
    assert secret_key not in warn
    assert "quá tải" in warn
