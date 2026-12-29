"""Zero-cost multi-provider AI Gateway & Fallback Router with self-correction loop.

Priority chain:
  1. Google AI Studio (Gemini Flash Free Tier) - supports Vision/OCR & Structured JSON
  2. Groq API (Free Tier) - fast JSON generation
  3. OpenRouter (:free models)
  4. Offline local rule-based fallback when no keys are configured
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any, Literal

import httpx

from app.config import Settings

ProviderId = Literal["gemini", "groq", "openrouter"]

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


def _extract_json_object(raw: str) -> dict[str, Any]:
    s = raw.strip()
    # Strip optional markdown code fences
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*```$", "", s)
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    # Fallback: locate first { ... } block
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end != -1 and end > start:
        obj = json.loads(s[start : end + 1])
        if isinstance(obj, dict):
            return obj
    raise ValueError("AI response did not contain a valid JSON object.")


class AIGatewayRouter:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def _call_gemini(
        self,
        prompt: str,
        image_bytes: bytes | None = None,
        image_mime: str = "image/jpeg",
    ) -> dict[str, Any]:
        api_key = self._settings.gemini_api_key.strip()
        if not api_key:
            raise RuntimeError("Gemini API key is not configured.")

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._settings.gemini_model}:generateContent"
        )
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
        async with httpx.AsyncClient(timeout=self._settings.request_timeout_sec) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code >= 400:
                detail = resp.text[:200].replace(api_key, "[REDACTED]")
                raise RuntimeError(f"HTTP {resp.status_code}: {detail}")
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return _extract_json_object(text)

    async def _call_openai_compat(
        self,
        endpoint: str,
        api_key: str,
        model: str,
        prompt: str,
    ) -> dict[str, Any]:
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
        async with httpx.AsyncClient(timeout=self._settings.request_timeout_sec) as client:
            resp = await client.post(endpoint, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return _extract_json_object(text)

    async def generate_dsl(
        self,
        problem_text: str,
        previous_error: str | None = None,
        previous_dsl: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], ProviderId]:
        prompt = f"Chuyển đề bài sau sang JSON Math DSL:\n\n{problem_text}"
        if previous_error and previous_dsl:
            prompt += (
                f"\n\nLần trước JSON bị lỗi kiểm chứng SymPy/Pydantic:\n{previous_error}\n"
                f"JSON cũ:\n{json.dumps(previous_dsl, ensure_ascii=False)}\n"
                f"Hãy sửa lại JSON cho hợp lệ 100%."
            )

        errors: list[str] = []

        if self._settings.gemini_api_key.strip():
            try:
                return await self._call_gemini(prompt), "gemini"
            except Exception as exc:
                errors.append(f"gemini: {exc}")

        if self._settings.groq_api_key.strip():
            try:
                res = await self._call_openai_compat(
                    endpoint="https://api.groq.com/openai/v1/chat/completions",
                    api_key=self._settings.groq_api_key.strip(),
                    model=self._settings.groq_model,
                    prompt=prompt,
                )
                return res, "groq"
            except Exception as exc:
                errors.append(f"groq: {exc}")

        if self._settings.openrouter_api_key.strip():
            try:
                res = await self._call_openai_compat(
                    endpoint="https://openrouter.ai/api/v1/chat/completions",
                    api_key=self._settings.openrouter_api_key.strip(),
                    model=self._settings.openrouter_model,
                    prompt=prompt,
                )
                return res, "openrouter"
            except Exception as exc:
                errors.append(f"openrouter: {exc}")

        raise RuntimeError("All configured AI providers failed: " + " | ".join(errors))

    async def generate_dsl_from_image(
        self,
        image_bytes: bytes,
        image_mime: str,
        extra_note: str = "",
    ) -> tuple[dict[str, Any], ProviderId]:
        if not self._settings.gemini_api_key.strip():
            raise RuntimeError("Chưa cấu hình GEMINI_API_KEY để nhận diện ảnh đề bài (OCR).")
        prompt = "Đọc đề bài Toán trong ảnh và chuyển sang JSON Math DSL chính xác."
        if extra_note.strip():
            prompt += f"\nGhi chú thêm của học sinh: {extra_note.strip()}"
        return await self._call_gemini(prompt, image_bytes=image_bytes, image_mime=image_mime), "gemini"
