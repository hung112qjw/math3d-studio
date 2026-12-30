"""FastAPI entrypoint for Math3D Studio Backend."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.ai_router import (
    AIGatewayRouter,
    AIParseError,
    GeminiBadRequestError,
    format_friendly_ai_error,
    sanitize_error,
)
from app.cache import MathCache, hash_problem_text
from app.config import get_settings
from app.local_parser import parse_local_fallback
from app.math_kernel import MathKernelError, compile_dsl
from app.presets import PRESETS, get_preset_by_id
from app.safe_expr import UnsafeExpressionError
from app.schemas import (
    CompileDSLRequest,
    PresetSummary,
    ProviderStatusResponse,
    SolveResponse,
    SolveTextRequest,
)

settings = get_settings()
cache = MathCache(settings)
ai_router = AIGatewayRouter(settings)

app = FastAPI(
    title="Math3D Studio API",
    version="0.1.0",
    description="Neuro-Symbolic Math Kernel (FastAPI + SymPy + Multi-Provider Free AI Router)",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _compile_local_fallback(text: str, warning: str, ai_retries: int) -> SolveResponse:
    try:
        local_dsl = parse_local_fallback(text)
        scene = compile_dsl(local_dsl)
    except (MathKernelError, ValidationError, UnsafeExpressionError, ValueError) as exc:
        safe_msg = sanitize_error(str(exc), settings)
        raise HTTPException(
            status_code=422,
            detail=f"Không thể phân tích đề bài sang mô hình 3D: {safe_msg}",
        ) from exc
    return SolveResponse(
        scene=scene,
        source="local_parser",
        cached=False,
        ai_retries=ai_retries,
        warning=warning,
        dsl_raw=local_dsl,
    )


def _resolve_image_mime(content_type: str | None, filename: str | None, data: bytes) -> str | None:
    ct = (content_type or "").split(";")[0].strip().lower()
    if ct == "image/jpg":
        ct = "image/jpeg"
    if ct.startswith("image/"):
        return ct
    if not ct or ct == "application/octet-stream":
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        if data.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        if data.startswith((b"GIF87a", b"GIF89a")):
            return "image/gif"
        if filename:
            ext = Path(filename).suffix.lower()
            ext_map = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
                ".gif": "image/gif",
            }
            if ext in ext_map:
                return ext_map[ext]
    return None


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "math3d-studio-backend"}


@app.get("/api/status", response_model=ProviderStatusResponse)
async def get_status() -> ProviderStatusResponse:
    return ProviderStatusResponse(
        has_ai_provider=settings.has_any_ai_provider,
        cache_backend=cache.backend_name,
        providers=settings.configured_providers(),
    )


@app.get("/api/presets", response_model=list[PresetSummary])
async def list_presets() -> list[PresetSummary]:
    return PRESETS


@app.get("/api/presets/{preset_id}", response_model=SolveResponse)
async def solve_preset(preset_id: str) -> SolveResponse:
    preset = get_preset_by_id(preset_id)
    if preset is None:
        raise HTTPException(status_code=404, detail=f"Preset '{preset_id}' not found.")
    try:
        scene = compile_dsl(preset.dsl)
    except (MathKernelError, ValidationError, UnsafeExpressionError) as exc:
        raise HTTPException(status_code=500, detail=f"Preset compile error: {exc}") from exc
    return SolveResponse(
        scene=scene,
        source="preset",
        cached=False,
        ai_retries=0,
        dsl_raw=preset.dsl,
    )


@app.post("/api/compile-dsl", response_model=SolveResponse)
async def compile_dsl_endpoint(req: CompileDSLRequest) -> SolveResponse:
    try:
        scene = compile_dsl(req.dsl)
    except (MathKernelError, ValidationError, UnsafeExpressionError) as exc:
        raise HTTPException(status_code=422, detail=sanitize_error(str(exc), settings)) from exc
    return SolveResponse(
        scene=scene,
        source="direct_dsl",
        cached=False,
        ai_retries=0,
        dsl_raw=req.dsl,
    )


@app.post("/api/solve/text", response_model=SolveResponse)
async def solve_text(req: SolveTextRequest) -> SolveResponse:
    text = req.problem_text.strip()
    if len(text) < 3:
        raise HTTPException(status_code=422, detail="Đề bài cần tối thiểu 3 ký tự hợp lệ.")

    key = hash_problem_text(text)

    # 1. Check cache (fail soft on corrupted entries)
    if req.use_cache:
        try:
            cached_item = await cache.get(key)
        except Exception:
            cached_item = None
        if cached_item is not None:
            dsl_cached, _provider = cached_item
            try:
                scene = compile_dsl(dsl_cached)
                return SolveResponse(
                    scene=scene,
                    source="cache",
                    cached=True,
                    ai_retries=0,
                    dsl_raw=dsl_cached,
                )
            except Exception:
                pass

    # 2. If AI providers are configured, call AI Gateway with self-correction loop
    if settings.has_any_ai_provider:
        prev_error: str | None = None
        prev_dsl: dict[str, Any] | None = None
        max_retries = max(0, settings.max_ai_retries)
        deadline = time.monotonic() + float(settings.total_ai_budget_sec)
        attempts_used = 0

        for attempt in range(max_retries + 1):
            if time.monotonic() >= deadline - 0.2:
                break
            attempts_used = attempt + 1
            current_dsl: dict[str, Any] | None = None
            try:
                current_dsl, provider = await ai_router.generate_dsl(
                    text,
                    previous_error=prev_error,
                    previous_dsl=prev_dsl,
                    deadline=deadline,
                )
                scene = compile_dsl(current_dsl)
                await cache.set(key, current_dsl, provider)
                return SolveResponse(
                    scene=scene,
                    source=provider,
                    cached=False,
                    ai_retries=attempt,
                    dsl_raw=current_dsl,
                )
            except (MathKernelError, ValidationError, UnsafeExpressionError, AIParseError, ValueError, json.JSONDecodeError) as exc:
                prev_error = sanitize_error(str(exc), settings)
                prev_dsl = current_dsl
            except Exception as exc:
                friendly = format_friendly_ai_error(exc, settings)
                warning = f"{friendly} Đã chuyển sang bộ phân tích cục bộ."
                return _compile_local_fallback(text, warning=warning, ai_retries=attempt)

        # Retry exhaustion / deadline reached -> truthful fallback warning
        reason = format_friendly_ai_error(prev_error, settings) if prev_error and "{" in prev_error else (prev_error or "Hết thời gian chờ AI")
        warning = (
            f"AI không tạo được mô hình hợp lệ sau {attempts_used} lần thử ({reason}). "
            "Đã chuyển sang bộ phân tích cục bộ + SymPy Kernel."
        )
        return _compile_local_fallback(text, warning=warning, ai_retries=attempts_used)

    # 3. Offline local fallback (no API keys configured yet)
    return _compile_local_fallback(
        text,
        warning=(
            "Chưa cấu hình API key AI (Gemini / Groq / OpenRouter) trong backend/.env. "
            "Đang sử dụng bộ phân tích cục bộ + SymPy Kernel."
        ),
        ai_retries=0,
    )


@app.post("/api/solve/image", response_model=SolveResponse)
async def solve_image(
    file: UploadFile = File(...),
    note: str = Form(default=""),
) -> SolveResponse:
    if not settings.gemini_api_key.strip():
        raise HTTPException(
            status_code=503,
            detail="Tính năng nhận diện ảnh đề bài cần GEMINI_API_KEY trong backend/.env.",
        )

    image_bytes = await file.read()
    if len(image_bytes) == 0:
        raise HTTPException(status_code=400, detail="Tệp hình ảnh rỗng. Vui lòng chọn ảnh hợp lệ.")
    if len(image_bytes) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Ảnh vượt quá dung lượng tối đa 8MB.")

    resolved_mime = _resolve_image_mime(file.content_type, file.filename, image_bytes)
    if resolved_mime is None:
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ tệp hình ảnh (PNG, JPG, WebP).")

    prev_error: str | None = None
    prev_dsl: dict[str, Any] | None = None
    max_retries = max(0, settings.max_ai_retries)
    deadline = time.monotonic() + float(settings.total_ai_budget_sec)

    for attempt in range(max_retries + 1):
        current_dsl: dict[str, Any] | None = None
        try:
            current_dsl, provider = await ai_router.generate_dsl_from_image(
                image_bytes=image_bytes,
                image_mime=resolved_mime,
                extra_note=note,
                previous_error=prev_error,
                previous_dsl=prev_dsl,
                deadline=deadline,
            )
            scene = compile_dsl(current_dsl)
            return SolveResponse(
                scene=scene,
                source=provider,
                cached=False,
                ai_retries=attempt,
                dsl_raw=current_dsl,
            )
        except GeminiBadRequestError as exc:
            raise HTTPException(
                status_code=400,
                detail="Ảnh đề bài không hợp lệ hoặc bị hỏng, Gemini không thể xử lý.",
            ) from exc
        except (MathKernelError, ValidationError, UnsafeExpressionError, AIParseError, ValueError, json.JSONDecodeError) as exc:
            prev_error = sanitize_error(str(exc), settings)
            prev_dsl = current_dsl
            if attempt >= max_retries or time.monotonic() >= deadline - 0.2:
                clean_reason = format_friendly_ai_error(prev_error, settings) if "{" in prev_error else prev_error
                raise HTTPException(
                    status_code=422,
                    detail=f"Lỗi kiểm chứng mô hình toán từ ảnh sau {attempt + 1} lần thử: {clean_reason}",
                ) from exc
        except Exception as exc:
            friendly = format_friendly_ai_error(exc, settings)
            raise HTTPException(
                status_code=502,
                detail=friendly,
            ) from exc

    raise HTTPException(status_code=422, detail="Không thể phân tích ảnh đề bài.")


@app.delete("/api/cache")
async def clear_cache() -> dict[str, int]:
    deleted = cache.clear()
    return {"deleted_entries": deleted}
