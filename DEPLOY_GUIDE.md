# Hướng dẫn Deploy Miễn phí từ A → Z — Math3D Studio

> **Mục tiêu:** Đưa **Math3D Studio** (`D:\math3d-studio`) lên internet **\$0/tháng**, **không dùng Cloudflare**, **không cần thẻ tín dụng** bằng **GitHub + Render Free (Backend) + Vercel Hobby (Frontend)**.
> *(File này không chứa API key thật. Tuyệt đối không commit `backend/.env`.)*

---

## 1. Hiện trạng dự án (Đã chuẩn bị sẵn 100%)
- **Git repo độc lập:** `D:\math3d-studio` (nhánh `main`, đã có commit đầu tiên).
- **Bảo mật:** `.gitignore` đã chặn `.env`, `**/data/*.db`, `.venv/`, `node_modules/`, `dist/`.
- **Backend (`backend/`):** Python FastAPI + SymPy + NumPy + Gemini AI (`gemini-3.5-flash-lite`, gửi key qua HTTP header `x-goog-api-key`).
  - Đã có sẵn `backend/Dockerfile`, `backend/.dockerignore`, và `render.yaml` ở thư mục gốc.
  - Unit tests: `.\.venv\Scripts\python.exe -m pytest -q` (7/7 passed).
- **Frontend (`frontend/`):** Vite + React + TypeScript + Tailwind CSS + Three.js/R3F + KaTeX + Zustand.
  - `frontend/src/api.ts` đã hỗ trợ biến môi trường `VITE_API_BASE_URL`.
  - Đã có sẵn `frontend/vercel.json` (SPA rewrite) và `frontend/.env.example`.
  - Build: `npm.cmd run build` (pass sạch).

---

## 2. Prompt gợi ý để giao cho Antigravity IDE làm tự động

Mở thư mục **`D:\math3d-studio`** trong Antigravity IDE và gửi yêu cầu:

```text
Hãy đọc DEPLOY_GUIDE.md và triển khai dự án Math3D Studio này lên GitHub -> Render Free (Backend) -> Vercel Hobby (Frontend).
Không dùng Cloudflare, không commit backend/.env.
Nếu cần biến môi trường GEMINI_API_KEY thì nhắc mình tự nhập trên dashboard Render (không ghi secret vào git).
```

---

## 3. Các bước triển khai chi tiết

### Bước 1: Tạo repo GitHub & đẩy code
1. Mở https://github.com/new
2. Đặt tên repo: **`math3d-studio`** (Private hoặc Public đều được, **không** tích README / `.gitignore` / License).
3. Chạy lệnh tại `D:\math3d-studio`:
   ```powershell
   cd D:\math3d-studio
   git remote add origin https://github.com/<USERNAME>/math3d-studio.git
   git push -u origin main
   ```

### Bước 2: Deploy Backend lên Render (Free, không cần thẻ)
1. Vào https://dashboard.render.com → đăng nhập bằng GitHub.
2. Chọn **New + → Blueprint** → chọn repo **`math3d-studio`** (Render tự đọc [render.yaml](./render.yaml)).
3. Điền **Environment Variables**:
   - `GEMINI_API_KEY`: `<Dán Gemini API Key — khuyên tạo key mới tại https://aistudio.google.com/apikey>`
   - `GEMINI_MODEL`: `gemini-3.5-flash-lite` *(đã cấu hình sẵn trong `render.yaml`)*
   - `CORS_ORIGINS`: `*` *(tạm thời, sau Bước 3 sẽ đổi thành đúng URL Vercel)*
   - *(Tùy chọn)* `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `UPSTASH_REDIS_REST_URL`, `UPSTASH_REDIS_REST_TOKEN`
4. Bấm **Apply / Deploy**.
5. Chờ build Docker xong, kiểm tra `https://<TEN-SERVICE>.onrender.com/api/health` trả về `{"status":"ok","service":"math3d-studio-backend"}`.

### Bước 3: Deploy Frontend lên Vercel (Hobby Free, không cần thẻ)
1. Vào https://vercel.com/new → đăng nhập bằng GitHub → chọn repo **`math3d-studio`**.
2. Cấu hình:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Thêm **Environment Variable**:
   - `VITE_API_BASE_URL` = `https://<TEN-SERVICE>.onrender.com` *(không có dấu `/` ở cuối)*
4. Bấm **Deploy**.
5. Copy URL Vercel nhận được (ví dụ `https://math3d-studio.vercel.app`).

### Bước 4: Khóa CORS đúng domain Vercel
1. Quay lại Render → Service `math3d-studio-api` → **Environment**.
2. Đổi `CORS_ORIGINS` từ `*` thành đúng URL Vercel (ví dụ `https://math3d-studio.vercel.app`).
3. Lưu để Render tự redeploy.

---

## 4. Checklist kiểm tra sau khi deploy
- [ ] `GET https://<RENDER_URL>/api/health` trả `200 OK`.
- [ ] `GET https://<RENDER_URL>/api/status` trả `has_ai_provider: true` và không lộ key.
- [ ] Mở `https://<VERCEL_URL>`: thanh trên hiện **`AI: Đã bật`**.
- [ ] Hình chóp `S.ABCD`: xoay camera thấy nét đứt động đổi theo góc nhìn, di chuột vào điểm hiện tọa độ căn thức.
- [ ] Tab Tích phân: bài diện tích `Oxy` hiển thị 2D có lưới Descartes; bài khối tròn xoay hiển thị 3D mượt mà có hệ trục `Oxyz`.
- [ ] Nhập 1 đề bài mới → Gemini AI trả về mô hình 3D thật không lỗi CORS.

---

## 5. Lưu ý vận hành Free Tier
- **Render Free** sẽ tự ngủ sau ~15 phút không có truy cập; lần mở đầu tiên sau khi ngủ mất khoảng **30–50 giây** để thức dậy (các lần sau phản hồi nhanh bình thường).
- Ổ đĩa container trên Render Free bị reset mỗi lần redeploy → nếu muốn cache SHA-256 bền vững lâu dài, tạo thêm 1 database miễn phí tại [Upstash Redis](https://upstash.com) và điền `UPSTASH_REDIS_REST_URL` + `UPSTASH_REDIS_REST_TOKEN` vào Render.
