"""Zero-cost multi-provider AI Gateway & Fallback Router with self-correction loop.

Priority chain:
  1. Google AI Studio (Gemini Flash Free Tier) - supports Vision/OCR & Structured JSON
  2. Groq API (Free Tier) - fast JSON generation
  3. OpenRouter (:free models)
  4. Offline local rule-based fallback when no keys are configured
"""

from __future__ import annotations

import asyncio
import base64
import json
import re
import time
from typing import Any, Literal

import httpx

from app.config import Settings

ProviderId = Literal["gemini", "groq", "openrouter"]

_GEMINI_FALLBACK_MODELS: tuple[str, ...] = ("gemini-3.5-flash", "gemini-3.6-flash")
_TRANSIENT_HTTP_CODES: frozenset[int] = frozenset({404, 429, 500, 502, 503, 504})


class GeminiBadRequestError(RuntimeError):
    """Raised when Gemini rejects the payload with HTTP 400 (e.g., corrupt image)."""


class AIParseError(ValueError):
    """Raised when an AI provider returns text that cannot be parsed as a MathDSL JSON object."""


SYSTEM_PROMPT = """Bạn là bộ chuyển đổi đề bài Toán THPT Việt Nam (lớp 11 & 12) sang JSON Math DSL chính xác.
TUYỆT ĐỐI chỉ trả về DUY NHẤT 1 JSON object hợp lệ (không markdown, không giải thích ngoài JSON).

Hỗ trợ 3 domain:
1. "solid_geometry":
{
  "domain": "solid_geometry",
  "title": "Tên ngắn gọn",
  "problem_statement": "Đề bài",
  "parameters": {"a": 2.4},
  "solid_kind": "pyramid" | "prism" | "tetrahedron" | "cone" | "cylinder" | "sphere",
  "base": {
    "type": "square" | "rectangle" | "right_triangle" | "equilateral_triangle" | "isosceles_triangle" | "parallelogram" | "rhombus" | "trapezoid",
    "vertices": ["A","B","C","D"],
    "side": "a"
  },
  "constraints": [
    {"type": "perpendicular_to_plane", "segment": ["S","A"], "plane": ["A","B","C"], "length": "a * sqrt(2)"},
    {"type": "midpoint", "point": "M", "of": ["S","C"]}
  ],
  "steps": [
    {
      "step_id": 1,
      "title": "Tên bước",
      "explanation": "Giải thích có công thức KaTeX $...$",
      "construct": [],
      "highlights": [{"type": "segment", "from": "A", "to": "M", "style": "solid", "color": "#f59e0b"}]
    }
  ]
}
Các constraint hỗ trợ: perpendicular_to_plane, regular_pyramid, vertical_prism, midpoint, ratio_point, centroid, foot_of_perpendicular, cone, cylinder, sphere, section_plane.

2. "calculus_3d":
{
  "domain": "calculus_3d",
  "title": "Tên ngắn gọn",
  "problem_statement": "Đề bài",
  "subtype": "solid_of_revolution" | "area_between_curves" | "cross_section_volume",
  "axis": "Ox",
  "bounds": {"a": 1, "b": 4},
  "functions": [
    {"id": "f1", "expr": "sqrt(x)", "label": "y = \\\\sqrt{x}", "color": "#38bdf8"},
    {"id": "f2", "expr": "0", "label": "y = 0", "color": "#94a3b8"}
  ],
  "visualization": {"default_slices": 24, "allow_riemann_slider": true, "revolution_angle_deg": 360},
  "steps": [{"step_id": 1, "title": "Bước 1", "explanation": "..."}]
}

3. "oxyz":
{
  "domain": "oxyz",
  "title": "Tên ngắn gọn",
  "problem_statement": "Đề bài",
  "points": [{"name": "A", "coords": [1,2,3], "color": "#f59e0b"}],
  "planes": [{"name": "P", "a": 1, "b": 2, "c": 2, "d": -3, "color": "#22d3ee", "opacity": 0.28}],
  "lines": [{"name": "d", "point": [0,0,0], "direction": [1,2,2], "color": "#ef4444"}],
  "spheres": [{"name": "S", "center": [1,-1,2], "radius": 3, "color": "#60a5fa", "opacity": 0.16}],
  "steps": []
}
"""


def sanitize_error(msg: str, settings: Settings | None = None) -> str:
    """Scrub configured API keys/tokens and Authorization headers from error text."""
    out = str(msg)
    if settings is not None:
        secrets = [
            settings.gemini_api_key.strip(),
            settings.groq_api_key.strip(),
            settings.openrouter_api_key.strip(),
            settings.upstash_redis_rest_token.strip(),
        ]
        for secret in secrets:
            if secret:
                out = out.replace(secret, "[REDACTED]")
    out = re.sub(r"Bearer\s+[A-Za-z0-9._\-+/=]+", "Bearer [REDACTED]", out, flags=re.IGNORECASE)
    out = re.sub(r"(x-goog-api-key[\"':=\s]+)[A-Za-z0-9_\-]+", r"\1[REDACTED]", out, flags=re.IGNORECASE)
    out = re.sub(r"([?&]key=)[^&\s]+", r"\1[REDACTED]", out, flags=re.IGNORECASE)
    out = re.sub(r"AIza[0-9A-Za-z_\-]{10,}", "[REDACTED]", out)
    out = re.sub(r"gsk_[0-9A-Za-z_\-]{10,}", "[REDACTED]", out)
    out = re.sub(r"sk-or-[0-9A-Za-z_\-]{10,}", "[REDACTED]", out)
    return out


def format_friendly_ai_error(exc_or_msg: object, settings: Settings | None = None) -> str:
    """Convert raw upstream AI errors (including Gemini JSON dumps) into clean Vietnamese messages."""
    raw = sanitize_error(str(exc_or_msg), settings)
    low = raw.lower()

    if "hết thời gian" in low or "timeout" in low or "timed out" in low:
        return "Hết thời gian chờ phản hồi từ dịch vụ AI. Vui lòng thử lại sau."
    if "503" in low or "unavailable" in low or "high demand" in low or "overloaded" in low:
        return "Dịch vụ AI hiện đang quá tải tạm thời. Vui lòng thử lại sau ít phút."
    if "429" in low or "resource_exhausted" in low or "rate limit" in low or "quota" in low:
        return "Dịch vụ AI đang chạm giới hạn tốc độ. Vui lòng thử lại sau ít phút."
    if "401" in low or "403" in low or "api_key_invalid" in low or "permission_denied" in low:
        return "API key AI không hợp lệ hoặc không có quyền truy cập."
    if "404" in low or "not_found" in low:
        return "Model AI hiện không khả dụng. Vui lòng thử lại sau."
    if "500" in low or "502" in low or "504" in low or "bad gateway" in low:
        return "Máy chủ AI đang gặp sự cố tạm thời. Vui lòng thử lại sau."
    if "400" in low or "invalid_argument" in low:
        return "Dữ liệu gửi lên AI không hợp lệ."
    if "blockreason" in low or "safety" in low:
        return "AI từ chối xử lý nội dung này do chính sách an toàn."
    if "transporterror" in low or "connecterror" in low or "connection" in low:
        return "Không thể kết nối tới dịch vụ AI. Vui lòng kiểm tra kết nối mạng."

    cleaned = re.sub(r"\{[\s\S]*\}", "", raw).strip(" :.-")
    if not cleaned or len(cleaned) > 160:
        return "Dịch vụ AI tạm thời không khả dụng. Vui lòng thử lại sau."
    return cleaned


def _unwrap_json_candidate(obj: Any) -> dict[str, Any] | None:
    if isinstance(obj, dict):
        return obj
    if isinstance(obj, list) and len(obj) == 1 and isinstance(obj[0], dict):
        return obj[0]
    return None


def _extract_json_object(raw: str) -> dict[str, Any]:
    s = raw.strip()
    # Strip optional markdown code fences
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*```$", "", s).strip()
    try:
        unwrapped = _unwrap_json_candidate(json.loads(s))
        if unwrapped is not None:
            return unwrapped
    except json.JSONDecodeError:
        pass

    # Fallback: try single-element array [ {...} ] or object { ... }
    arr_start = s.find("[")
    arr_end = s.rfind("]")
    obj_start = s.find("{")
    obj_end = s.rfind("}")
    if arr_start != -1 and arr_end > arr_start and (obj_start == -1 or arr_start < obj_start):
        try:
            unwrapped = _unwrap_json_candidate(json.loads(s[arr_start : arr_end + 1]))
            if unwrapped is not None:
                return unwrapped
        except json.JSONDecodeError:
            pass

    if obj_start != -1 and obj_end != -1 and obj_end > obj_start:
        try:
            unwrapped = _unwrap_json_candidate(json.loads(s[obj_start : obj_end + 1]))
            if unwrapped is not None:
                return unwrapped
        except json.JSONDecodeError as exc:
            raise AIParseError("AI response did not contain a valid JSON object.") from exc
    raise AIParseError("AI response did not contain a valid JSON object.")


def _extract_gemini_text(data: dict[str, Any]) -> str:
    prompt_fb = data.get("promptFeedback")
    if isinstance(prompt_fb, dict) and prompt_fb.get("blockReason"):
        raise RuntimeError(f"Gemini blocked the prompt (blockReason: {prompt_fb['blockReason']}).")

    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise RuntimeError("Gemini returned no candidates.")

    cand = candidates[0] if isinstance(candidates[0], dict) else {}
    content = cand.get("content") if isinstance(cand.get("content"), dict) else {}
    parts = content.get("parts") if isinstance(content.get("parts"), list) else []

    texts: list[str] = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        if part.get("thought") is True:
            continue
        txt = part.get("text")
        if isinstance(txt, str) and txt.strip():
            texts.append(txt)

    joined = "\n".join(texts).strip()
    if not joined:
        finish_reason = cand.get("finishReason", "UNKNOWN")
        raise RuntimeError(f"Gemini returned empty text (finishReason: {finish_reason}).")
    return joined


class AIGatewayRouter:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _sanitize_error(self, msg: str) -> str:
        return sanitize_error(msg, self._settings)

    def _gemini_model_chain(self) -> list[str]:
        raw = [self._settings.gemini_model.strip() or "gemini-3.5-flash-lite", *_GEMINI_FALLBACK_MODELS]
        chain: list[str] = []
        for m in raw:
            if m and m not in chain:
                chain.append(m)
        return chain

    def _remaining_budget(self, deadline: float) -> float:
        return deadline - time.monotonic()

    async def _call_gemini(
        self,
        prompt: str,
        image_bytes: bytes | None = None,
        image_mime: str = "image/jpeg",
        deadline: float | None = None,
    ) -> dict[str, Any]:
        api_key = self._settings.gemini_api_key.strip()
        if not api_key:
            raise RuntimeError("Gemini API key is not configured.")

        if deadline is None:
            deadline = time.monotonic() + float(self._settings.total_ai_budget_sec)

        parts: list[dict[str, Any]] = [{"text": prompt}]
        if image_bytes:
            parts.append(
                {
                    "inline_data": {
                        "mime_type": image_mime,
                        "data": base64.b64encode(image_bytes).decode("ascii"),
                    }
                }
            )
        headers = {
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }

        models = self._gemini_model_chain()
        last_error: Exception | None = None

        for idx, model_name in enumerate(models):
            remaining = self._remaining_budget(deadline)
            if remaining <= 0.2:
                raise RuntimeError("Hết thời gian chờ AI (45s).")

            per_req_timeout = min(float(self._settings.request_timeout_sec), max(remaining, 0.5))
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model_name}:generateContent"
            )
            try:
                async with httpx.AsyncClient(timeout=per_req_timeout) as client:
                    resp = await client.post(url, headers=headers, json=payload)

                if resp.status_code == 400:
                    detail = self._sanitize_error(resp.text[:240])
                    raise GeminiBadRequestError(f"HTTP 400 ({model_name}): {detail}")

                if resp.status_code in _TRANSIENT_HTTP_CODES:
                    detail = self._sanitize_error(resp.text[:200])
                    last_error = RuntimeError(f"HTTP {resp.status_code} ({model_name}): {detail}")
                    if idx < len(models) - 1:
                        rem_after = self._remaining_budget(deadline)
                        if resp.status_code in (429, 503) and rem_after > 1.0:
                            await asyncio.sleep(min(0.5, rem_after - 0.5))
                        continue
                    raise last_error

                if resp.status_code >= 400:
                    detail = self._sanitize_error(resp.text[:200])
                    raise RuntimeError(f"HTTP {resp.status_code} ({model_name}): {detail}")

                data = resp.json()
                text = _extract_gemini_text(data)
                return _extract_json_object(text)

            except GeminiBadRequestError:
                raise
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                last_error = RuntimeError(f"Gemini transport/timeout ({model_name}): {self._sanitize_error(str(exc))}")
                if idx < len(models) - 1:
                    rem_after = self._remaining_budget(deadline)
                    if rem_after > 1.0:
                        await asyncio.sleep(min(0.5, rem_after - 0.5))
                    continue
                raise last_error from exc

        raise last_error or RuntimeError("Gemini failed across all fallback models.")

    async def _call_openai_compat(
        self,
        endpoint: str,
        api_key: str,
        model: str,
        prompt: str,
        deadline: float | None = None,
    ) -> dict[str, Any]:
        if deadline is None:
            deadline = time.monotonic() + float(self._settings.total_ai_budget_sec)
        remaining = self._remaining_budget(deadline)
        if remaining <= 0.2:
            raise RuntimeError("Hết thời gian chờ AI (45s).")

        per_req_timeout = min(float(self._settings.request_timeout_sec), max(remaining, 0.5))
        payload = {
            "model": model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        }
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=per_req_timeout) as client:
                resp = await client.post(endpoint, headers=headers, json=payload)
            if resp.status_code >= 400:
                detail = self._sanitize_error(resp.text[:200])
                raise RuntimeError(f"HTTP {resp.status_code}: {detail}")
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return _extract_json_object(text)
        except httpx.HTTPError as exc:
            raise RuntimeError(self._sanitize_error(str(exc))) from exc

    async def generate_dsl(
        self,
        problem_text: str,
        previous_error: str | None = None,
        previous_dsl: dict[str, Any] | None = None,
        deadline: float | None = None,
    ) -> tuple[dict[str, Any], ProviderId]:
        if deadline is None:
            deadline = time.monotonic() + float(self._settings.total_ai_budget_sec)
        if self._remaining_budget(deadline) <= 0.2:
            raise RuntimeError("Hết thời gian chờ AI (45s).")

        prompt = f"Chuyển đề bài sau sang JSON Math DSL:\n\n{problem_text}"
        if previous_error:
            prompt += f"\n\nLần trước JSON bị lỗi kiểm chứng SymPy/Pydantic:\n{previous_error}"
            if previous_dsl is not None:
                prompt += f"\nJSON cũ:\n{json.dumps(previous_dsl, ensure_ascii=False)}"
            prompt += "\nHãy sửa lại JSON cho hợp lệ 100%."

        errors: list[str] = []
        parse_errors: list[str] = []

        if self._settings.gemini_api_key.strip() and self._remaining_budget(deadline) > 0.2:
            try:
                return await self._call_gemini(prompt, deadline=deadline), "gemini"
            except (AIParseError, json.JSONDecodeError) as exc:
                msg = f"gemini: {self._sanitize_error(str(exc))}"
                errors.append(msg)
                parse_errors.append(msg)
            except Exception as exc:
                errors.append(f"gemini: {self._sanitize_error(str(exc))}")

        if self._settings.groq_api_key.strip() and self._remaining_budget(deadline) > 0.2:
            try:
                res = await self._call_openai_compat(
                    endpoint="https://api.groq.com/openai/v1/chat/completions",
                    api_key=self._settings.groq_api_key.strip(),
                    model=self._settings.groq_model,
                    prompt=prompt,
                    deadline=deadline,
                )
                return res, "groq"
            except (AIParseError, json.JSONDecodeError) as exc:
                msg = f"groq: {self._sanitize_error(str(exc))}"
                errors.append(msg)
                parse_errors.append(msg)
            except Exception as exc:
                errors.append(f"groq: {self._sanitize_error(str(exc))}")

        if self._settings.openrouter_api_key.strip() and self._remaining_budget(deadline) > 0.2:
            try:
                res = await self._call_openai_compat(
                    endpoint="https://openrouter.ai/api/v1/chat/completions",
                    api_key=self._settings.openrouter_api_key.strip(),
                    model=self._settings.openrouter_model,
                    prompt=prompt,
                    deadline=deadline,
                )
                return res, "openrouter"
            except (AIParseError, json.JSONDecodeError) as exc:
                msg = f"openrouter: {self._sanitize_error(str(exc))}"
                errors.append(msg)
                parse_errors.append(msg)
            except Exception as exc:
                errors.append(f"openrouter: {self._sanitize_error(str(exc))}")

        if parse_errors:
            raise AIParseError(self._sanitize_error(" | ".join(parse_errors)))

        raise RuntimeError(
            self._sanitize_error("All configured AI providers failed: " + " | ".join(errors))
        )

    async def generate_dsl_from_image(
        self,
        image_bytes: bytes,
        image_mime: str,
        extra_note: str = "",
        previous_error: str | None = None,
        previous_dsl: dict[str, Any] | None = None,
        deadline: float | None = None,
    ) -> tuple[dict[str, Any], ProviderId]:
        if not self._settings.gemini_api_key.strip():
            raise RuntimeError("Chưa cấu hình GEMINI_API_KEY để nhận diện ảnh đề bài (OCR).")
        if deadline is None:
            deadline = time.monotonic() + float(self._settings.total_ai_budget_sec)
        if self._remaining_budget(deadline) <= 0.2:
            raise RuntimeError("Hết thời gian chờ AI (45s).")

        prompt = "Đọc đề bài Toán trong ảnh và chuyển sang JSON Math DSL chính xác."
        if extra_note.strip():
            prompt += (
                f"\nYÊU CẦU CHỈ ĐỊNH BÀI CẦN GIẢI TỪ HỌC SINH: \"{extra_note.strip()}\". "
                "Nếu trong ảnh có nhiều câu/bài tập, CHỈ trích xuất và giải ĐÚNG câu/bài/ý được học sinh chỉ định, bỏ qua các bài còn lại."
            )
        if previous_error:
            prompt += f"\n\nLần trước JSON bị lỗi kiểm chứng SymPy/Pydantic:\n{previous_error}"
            if previous_dsl is not None:
                prompt += f"\nJSON cũ:\n{json.dumps(previous_dsl, ensure_ascii=False)}"
            prompt += "\nHãy sửa lại JSON cho hợp lệ 100%."

        return (
            await self._call_gemini(
                prompt,
                image_bytes=image_bytes,
                image_mime=image_mime,
                deadline=deadline,
            ),
            "gemini",
        )
