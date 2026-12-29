"""FastAPI entrypoint for Math3D Studio Backend."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.ai_router import AIGatewayRouter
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
        raise HTTPException(status_code=422, detail=str(exc)) from exc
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
    key = hash_problem_text(text)

    # 1. Check cache
    if req.use_cache:
        cached_item = await cache.get(key)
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
                # Stale/corrupted cache entry -> continue to re-solve
                pass

    # 2. If AI providers are configured, call AI Gateway with self-correction loop
    if settings.has_any_ai_provider:
        prev_error: str | None = None
        prev_dsl: dict[str, Any] | None = None
        max_retries = settings.max_ai_retries
        for attempt in range(max_retries + 1):
            try:
                dsl_raw, provider = await ai_router.generate_dsl(
                    text,
                    previous_error=prev_error,
                    previous_dsl=prev_dsl,
                )
                scene = compile_dsl(dsl_raw)
                await cache.set(key, dsl_raw, provider)
                return SolveResponse(
                    scene=scene,
                    source=provider,
                    cached=False,
                    ai_retries=attempt,
                    dsl_raw=dsl_raw,
                )
            except (MathKernelError, ValidationError, UnsafeExpressionError) as exc:
                prev_error = str(exc)
                prev_dsl = dsl_raw if "dsl_raw" in locals() else None
            except Exception as exc:
                # All providers unreachable or rate limited -> fallback cleanly
                warning = f"AI Gateway tạm thời lỗi ({exc}). Đã chuyển sang bộ phân tích cục bộ."
                local_dsl = parse_local_fallback(text)
                scene = compile_dsl(local_dsl)
                return SolveResponse(
                    scene=scene,
                    source="local_parser",
                    cached=False,
                    ai_retries=attempt,
                    warning=warning,
                    dsl_raw=local_dsl,
                )

    # 3. Offline local fallback (no API keys configured yet)
    local_dsl = parse_local_fallback(text)
    scene = compile_dsl(local_dsl)
    return SolveResponse(
        scene=scene,
        source="local_parser",
        cached=False,
        ai_retries=0,
        warning=(
            "Chưa cấu hình API key AI (Gemini / Groq / OpenRouter) trong backend/.env. "
            "Đang sử dụng bộ phân tích cục bộ + SymPy Kernel."
        ),
        dsl_raw=local_dsl,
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
    content_type = file.content_type or "image/jpeg"
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ tệp hình ảnh (PNG, JPG, WebP).")

    image_bytes = await file.read()
    if len(image_bytes) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Ảnh vượt quá dung lượng tối đa 8MB.")

    try:
        dsl_raw, provider = await ai_router.generate_dsl_from_image(
            image_bytes=image_bytes,
            image_mime=content_type,
            extra_note=note,
        )
        scene = compile_dsl(dsl_raw)
    except (MathKernelError, ValidationError, UnsafeExpressionError) as exc:
        raise HTTPException(status_code=422, detail=f"Lỗi kiểm chứng mô hình toán: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Lỗi gọi Gemini OCR: {exc}") from exc

    return SolveResponse(
        scene=scene,
        source=provider,
        cached=False,
        ai_retries=0,
        dsl_raw=dsl_raw,
    )


@app.delete("/api/cache")
async def clear_cache() -> dict[str, int]:
    deleted = cache.clear()
    return {"deleted_entries": deleted}
