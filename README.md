# Math3D Studio — Ứng dụng Học Toán 3D THPT

Dự án được lưu độc lập tại `D:\math3d-studio` (tách biệt hoàn toàn với `d:\Project1`).

## Kiến trúc
- **`backend/`**: FastAPI + SymPy + NumPy + Pydantic v2 + SQLite SHA-256 Cache + Multi-Provider Free AI Router (`Gemini -> Groq -> OpenRouter`).
- **`frontend/`**: Vite + React + TypeScript + Tailwind CSS + Three.js / React Three Fiber / Drei + KaTeX + Zustand.

## Chạy Localhost (1-click)
Chạy file `D:\math3d-studio\start-local.bat` hoặc mở 2 terminal:

```powershell
# Terminal 1 — Backend (http://127.0.0.1:8000)
cd D:\math3d-studio\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Frontend (http://localhost:5173)
cd D:\math3d-studio\frontend
npm.cmd run dev
```

## Kích hoạt AI API sau này (Tùy chọn)
Hiện tại app đã chạy **100% offline/local** với 8 đề mẫu THPT kinh điển, bộ parser cục bộ và SymPy Kernel giải tọa độ/tích phân chính xác.

Khi có API key, sao chép `backend\.env.example` thành `backend\.env` và điền:
```env
GEMINI_API_KEY=your_google_ai_studio_key
GROQ_API_KEY=your_groq_key
OPENROUTER_API_KEY=your_openrouter_key
```
Khởi động lại backend là AI OCR ảnh + AI Gateway Router + Self-Correction Loop tự động bật.
