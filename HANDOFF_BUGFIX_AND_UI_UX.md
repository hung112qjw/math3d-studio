# HANDOFF: Hướng dẫn sửa lỗi gửi đề, tối ưu UI/UX & chạy vòng lặp tự sửa lỗi cho Math3D Studio

> **Mục đích:** Tài liệu bàn giao đầy đủ cho một AI Agent khác (ví dụ trong Antigravity IDE / CLI) tiếp nhận thư mục **`D:\math3d-studio`** để:
> 1. Sửa triệt để **tính năng gửi đề lên hiện đang không dùng được** (text & ảnh đề bài).
> 2. Cải thiện **UI/UX sao cho dễ nhìn, thoáng và trực quan hơn**.
> 3. Thực hiện quy trình kiểm thử & tự sửa lỗi có kiểm soát theo đúng chuẩn **`AUTO_BUGFIX_LOOP.md`** (được trích dẫn đầy đủ ở Phần 4 bên dưới).

---

## 1. Phạm vi & Hiện trạng dự án (Đọc kỹ trước khi làm)

- **Thư mục dự án độc lập:** `D:\math3d-studio` (Git repo riêng, nhánh `main`).
  - **TUYỆT ĐỐI KHÔNG** đụng chạm hay sửa bất kỳ file nào trong `d:\Project1` (đó là dự án cũ khác).
- **Cấu trúc chính:**
  - `backend/` — Python **FastAPI** + **SymPy** + **NumPy** + **Pydantic v2** + **SQLite SHA-256 Cache** + **Multi-Provider AI Router** (`Gemini -> Groq -> OpenRouter`).
    - Python venv: `D:\math3d-studio\backend\.venv\Scripts\python.exe`
    - File env cục bộ: `D:\math3d-studio\backend\.env` (đã có `GEMINI_API_KEY` cấu hình và đang được `.gitignore` chặn an toàn — **KHÔNG đọc/in/sửa/commit giá trị secret**).
    - Model Gemini hiện tại: `gemini-3.5-flash-lite` (đã đổi từ `gemini-2.5-flash` vì model cũ trả `404 Not Found` cho key mới).
    - Gửi API key qua HTTP header `x-goog-api-key` (không dùng query string `?key=...`).
    - Các file quan trọng:
      - `backend/app/main.py` — các endpoint `/api/health`, `/api/status`, `/api/presets`, `/api/presets/{id}`, `/api/solve/text`, `/api/solve/image`, `/api/compile-dsl`, `DELETE /api/cache`.
      - `backend/app/ai_router.py` — gọi Gemini / Groq / OpenRouter, parse JSON, retry/self-correction loop.
      - `backend/app/math_kernel.py` — giải tọa độ 3D, góc, thể tích, tích phân, định dạng căn thức & $\pi$ chính xác (`_fmt_exact_latex`), 240 điểm mẫu đường cong, `camera_hint`.
      - `backend/app/local_parser.py` — fallback cục bộ khi AI lỗi hoặc chưa có key.
      - `backend/app/presets.py` — 8 bài toán mẫu THPT (Hình học không gian, Tích phân, Oxyz).
      - `backend/app/schemas.py`, `backend/app/safe_expr.py`, `backend/app/cache.py`, `backend/app/config.py`.
      - `backend/tests/test_math_kernel.py` — 7 unit test nền (`pytest`).
  - `frontend/` — **Vite** + **React 18** + **TypeScript** (`strict: true`) + **Tailwind CSS v4** + **Three.js / `@react-three/fiber` / `@react-three/drei`** + **KaTeX** + **Zustand**.
    - Dev server port `5173`, proxy `/api` → `http://127.0.0.1:8000` (`frontend/vite.config.ts`).
    - Các file quan trọng:
      - `frontend/src/App.tsx` — layout 3 cột, top bar, theme switcher, responsive drawers.
      - `frontend/src/store.ts` — Zustand store (theme, activeStepId, focusStepPlane, autoHiddenLines, revolutionAngle, crossSectionPos, cameraRequest...).
      - `frontend/src/api.ts` — client gọi API (đã hỗ trợ `VITE_API_BASE_URL`).
      - `frontend/src/theme.ts` — 3 bảng màu: `paper` (SGK Sáng, mặc định), `chalkboard` (Bảng phấn), `studio` (Studio Tối).
      - `frontend/src/components/Scene3D.tsx` — 3D viewer, two-pass dynamic hidden-line dashed edges (`LessEqualDepth` + `GreaterDepth`), ký hiệu góc vuông `∟`, hệ trục `Oxyz` / lưới Descartes `Oxy` 2D, khóa xoay 2D cho bài diện tích hình phẳng, `LatheGeometry` 96 segments cho khối tròn xoay, hover điểm hiện tọa độ căn thức (`fmtNum`).
      - `frontend/src/components/SidebarLeft.tsx` — form nhập đề, thanh 16 ký hiệu toán học chèn nhanh, nút upload ảnh đề bài (OCR), thư viện đề mẫu.
      - `frontend/src/components/PanelRight.tsx` — hiển thị tiêu đề, đề bài KaTeX, metric cards SymPy, các bước giải tương tác (chỉ highlight khi bấm, nút `Chiếu vuông góc mặt phẳng` riêng).
      - `frontend/src/components/ViewportHUD.tsx`, `frontend/src/components/MathText.tsx`, `frontend/src/components/Modals.tsx`.
  - **File triển khai đã có sẵn:** `backend/Dockerfile`, `backend/.dockerignore`, `frontend/vercel.json`, `frontend/.env.example`, `render.yaml`, `DEPLOY_GUIDE.md`, `start-local.bat`.
- **Trạng thái server local:** Các background server cũ (`uvicorn :8000` và `vite :5173`) đã dừng sau khi server restart. Agent tiếp nhận cần khởi động lại cả hai khi test thực tế.

### Những thay đổi đã làm trước đó (không làm lại trừ khi có bug)
- Đã gỡ bỏ hoàn toàn phần **tích phân / lát cắt Riemann** (đúng chương trình Toán 12 THPT).
- Đã bật **nét đứt động theo góc nhìn 3D** (`LessEqualDepth` + `GreaterDepth`).
- Đã có **chế độ 2D `Oxy` thuần túy** (khóa xoay, kéo chuột trái/phải để pan) cho `area_between_curves`.
- Đã có **hệ trục tọa độ `Oxyz`** đầy đủ mũi tên, vạch chia, nhãn serif nghiêng cho mọi mô hình.
- Đã có **di chuột vào điểm ra tọa độ dạng căn thức** (`√2`, `2√3/3`, `12√2/5`, ...) và **KaTeX chính xác không làm tròn xấp xỉ** ở kết quả SymPy.
- Đã sửa lỗi tự giật camera khi bấm bước giải & thêm `onStart` hủy chuyển động camera ở `OrbitControls`.

---

## 2. Nhiệm vụ cụ thể cần Agent tiếp nhận thực hiện

### Nhiệm vụ A (Ưu tiên P0): Sửa triệt để tính năng gửi đề lên hiện không dùng được
Người dùng phản ánh: **"sửa lại tính năng gửi đề lên vì hiện tại không dùng được"**.
Các hướng cần kiểm tra & tái hiện bằng bằng chứng thực tế trước khi vá:
1. Kiểm tra server local (`http://127.0.0.1:8000/api/health`, `/api/status`) và console/network tab trên `http://localhost:5173` khi bấm **Dựng mô hình 3D** (gửi text) và khi **upload ảnh đề bài**.
2. Kiểm tra luồng **`POST /api/solve/text`**:
   - Request payload, encoding UTF-8 tiếng Việt + ký hiệu toán học (`⊥, ∥, √, ∠, ², ³`), `VITE_API_BASE_URL` / Vite proxy.
   - Timeout phía frontend/backend (`REQUEST_TIMEOUT_SEC=30` có thể quá ngắn nếu Gemini cần retry vòng lặp self-correction!).
   - Xử lý response khi **AI trả JSON hợp lệ nhưng thiếu trường/sai schema Pydantic/lỗi `math_kernel.py`** (vòng lặp retry hiện có trong `main.py` có bắt đúng lỗi và fallback hợp lý không? Có trả lỗi HTTP 500/422 khó hiểu không?).
   - Kiểm tra **`ai_router.py`** xem `gemini-3.5-flash-lite` (và fallback `gemini-3.5-flash` nếu cần) có bị lỗi 404/429/timeout/parse JSON markdown fence hay không. **Lưu ý bảo mật:** tuyệt đối không để lộ API key trong log hay response lỗi.
   - Kiểm tra **`POST /api/solve/image`**: multipart upload, `content_type`, kích thước ảnh, Gemini multimodal response, xử lý lỗi rõ ràng cho người dùng.
   - Kiểm tra UI state của `SidebarLeft.tsx` (`loading`, `error` banner có dễ thấy không? Form submit có bị chặn hay swallow lỗi không? Kết quả mới có cập nhật đúng `scene`, `dslRaw`, `source`, `warning` không?).
3. Viết / chạy test tự động (happy path, tiếng Việt có ký hiệu toán, JSON lỗi từ AI, timeout/error handling) và test trực tiếp trên trình duyệt thật.

### Nhiệm vụ B (Ưu tiên P1): Cải thiện UI/UX sao cho dễ nhìn hơn
Người dùng phản ánh: **"hãy fix lại ui/ux sao cho dễ nhìn hơn"**.
Các điểm cần rà soát và tinh chỉnh tối thiểu, hiệu quả cao:
1. Kiểm tra trên cả **3 bảng màu** (`SGK Sáng`, `Bảng phấn`, `Studio Tối`) và **2 kích thước màn hình** (desktop `1440×900` & hẹp `770×770` / mobile).
2. Độ tương phản chữ, viền, input, button, hộp lỗi/warning, thanh cuộn và công thức KaTeX.
3. Bố cục khung nhập đề + thanh chèn nhanh ký hiệu + thư viện đề mẫu ở `SidebarLeft.tsx`: dễ đọc, không chật chội, phân cấp rõ ràng giữa nút chính **Dựng mô hình 3D**, **Tải ảnh đề**, **JSON DSL**.
4. Khung 3D (`Scene3D.tsx`) & thanh `ViewportHUD.tsx`: nhãn đỉnh, Legend, thanh điều khiển dưới không đè lên hình vẽ / trục tọa độ / điểm `C` ở góc nhìn mặc định.
5. `PanelRight.tsx`: thông số SymPy gọn, dễ quét mắt, không tràn/scrollbar thừa, các bước giải dễ bấm đọc.

### Nhiệm vụ C (Tùy chọn khi kiểm thử UI): Dùng Chrome DevTools qua CLI / Antigravity IDE
- Người dùng cho phép: *"hãy sử dụng thêm anti gravity ide nếu cần vào chrome thông qua devtool, gọi bằng cli nhé"*.
- Ưu tiên công cụ kiểm thử trình duyệt/devtool sẵn có trong môi trường hiện tại (CLI Playwright / Chrome DevTools MCP / built-in browser). **Tuyệt đối không** đọc/trích xuất cookie cá nhân hay vượt kiểm soát truy cập.

### Cấu hình lệnh thực tế cho `D:\math3d-studio`
```yaml
PROJECT_NAME: "math3d-studio"
BASE_BRANCH: "main"
WORK_BRANCH_PREFIX: "ai-fix/"
RUN_MODE: "DISCOVER_TEST_AND_FIX"
REQUIRE_FEATURE_CONFIRMATION: false
TEST_ENV_BASE_URL: "http://localhost:5173"   # Backend API: http://127.0.0.1:8000
FEATURE_SCOPE_PATHS:
  - "backend/app"
  - "frontend/src"
  - "frontend/src/components"
TYPECHECK_CMD: "cd D:\\math3d-studio\\frontend && npx tsc --noEmit"
LINT_CMD: "None"
UNIT_TEST_CMD: "cd D:\\math3d-studio\\backend && .\\.venv\\Scripts\\python.exe -m pytest -q"
BUILD_CMD: "cd D:\\math3d-studio\\frontend && npm.cmd run build"
ALLOW_DEPENDENCY_CHANGES: false
AUTO_PUSH: false
```

### Lệnh khởi động 2 server local (PowerShell)
```powershell
# Terminal 1 — Backend FastAPI (:8000)
cd D:\math3d-studio\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend Vite (:5173)
cd D:\math3d-studio\frontend
npm.cmd run dev
```

---

## 3. Prompt gợi ý để giao cho Agent khác

```text
Mở thư mục D:\math3d-studio. Đọc kỹ file HANDOFF_BUGFIX_AND_UI_UX.md và thực hiện đầy đủ theo quy trình AUTO_BUGFIX_LOOP.md bên trong (từ Bước 0 đến Bước 6 trên nhánh ai-fix/...):
1. Lập FEATURE_TEST_MATRIX.md và BUGFIX_STATE.md, chạy baseline (backend pytest + frontend typecheck/build), khởi động lại Backend :8000 và Frontend :5173.
2. Tái hiện và sửa triệt để lỗi "gửi đề lên không dùng được" (POST /api/solve/text và POST /api/solve/image).
3. Rà soát & cải thiện UI/UX cho dễ nhìn hơn trên cả 3 bảng màu (SGK Sáng, Bảng phấn, Studio Tối) và kiểm tra bằng trình duyệt/DevTools (CLI nếu cần).
4. Không đụng tới d:\Project1, không đọc/in/commit backend/.env, không tự push lên remote.
```

---

## 4. Trích dẫn nguyên văn `AUTO_BUGFIX_LOOP.md` (do người dùng cung cấp)

````markdown
# AUTO_BUGFIX_LOOP.md — Hướng dẫn vòng lặp AI Agent tự liệt kê tính năng, kiểm thử & tự sửa lỗi

> Đặt file này ở thư mục gốc của repository (hoặc gắn vào system prompt / file quy tắc như `AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`).
> Vòng lặp gồm **3 nhiệm vụ nối tiếp**: (1) quét codebase để **liệt kê danh sách tính năng cần test** vào `FEATURE_TEST_MATRIX.md`, (2) **chạy kiểm thử thực tế** từng tính năng để phát hiện lỗi có bằng chứng, và (3) **sửa lỗi tối thiểu, kiểm chứng chống hồi quy (regression)** trên nhánh riêng.

```text
[Bước 0: Baseline + Lập FEATURE_TEST_MATRIX.md]
                  │
     (Nếu DISCOVER_ONLY hoặc cần duyệt) ──► WAITING_FEATURE_APPROVAL (Dừng)
                  │
                  ▼
     ┌──► [Bước 1: Chọn 1 nhiệm vụ ưu tiên cao nhất]
     │       ├── Có Bug OPEN/IN_PROGRESS (P0–P2)? ──► [Bước 2A: Tái hiện & RCA]
     │       │                                              │
     │       │                                              ▼
     │       │                                        [Bước 3: Sửa tối thiểu]
     │       │                                              │
     │       │                                              ▼
     │       │                                        [Bước 4: Verify & Chống regression]
     │       │                                              │
     │       │                                              ▼
     │       │                                        [Bước 5: Commit hoặc Rollback] ──┐
     │       │                                                                         │
     │       ├── Có Tính năng UNTESTED (P0–P2)? ────► [Bước 2B: Chạy test tính năng] ──┤
     │       │      ├── PASS ──► Cập nhật PASS (+ commit test nếu có)                  │
     │       │      └── FAIL ──► Ghi BUG-XXX OPEN vào BUGFIX_STATE.md                  │
     │       │                                                                         │
     │       └── Hết việc P0–P2 / Chạm Circuit Breaker ──► [Bước 6: Báo cáo & Dừng]    │
     └─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 1. Cấu hình dự án (Sửa trước khi chạy)

Thay thế các giá trị trong ngoặc nhọn `<...>` cho phù hợp với repository của bạn.

```yaml
PROJECT_NAME: "<tên-ứng-dụng>"
BASE_BRANCH: "main"
WORK_BRANCH_PREFIX: "ai-fix/"

# Chế độ chạy của vòng lặp:
# - DISCOVER_ONLY: chỉ quét code, xuất FEATURE_TEST_MATRIX.md để người duyệt
# - DISCOVER_TEST_AND_FIX: tự liệt kê tính năng -> test từng tính năng -> sửa lỗi phát hiện được
# - FIX_ONLY: bỏ qua liệt kê tính năng, chỉ sửa lỗi có sẵn từ test/log
RUN_MODE: "DISCOVER_TEST_AND_FIX"

# Cấu hình liệt kê & kiểm thử tính năng
REQUIRE_FEATURE_CONFIRMATION: false  # true = dừng sau Bước 0 để người duyệt danh sách tính năng trước khi test/sửa
TEST_ENV_BASE_URL: "<http://localhost:3000 | None>"  # CHỈ dùng local/staging, cấm trỏ tới production
TEST_ACCOUNT_HINT: "<tài khoản seed/test môi trường dev; KHÔNG ghi mật khẩu/token thật vào file này>"
FEATURE_SCOPE_PATHS:
  - "<src/pages hoặc src/app>"
  - "<src/routes hoặc src/api>"
  - "<src/services hoặc lib/features>"
MAX_TEST_CASES_PER_FEATURE: 5  # Số kịch bản trọng tâm mỗi tính năng (happy + edge + negative)

# Các lệnh kiểm tra (ghi None nếu dự án không có)
INSTALL_CMD: "<npm ci | pip install -r requirements.txt | go mod download>"
LINT_CMD: "<npm run lint | ruff check . | golangci-lint run>"
TYPECHECK_CMD: "<npx tsc --noEmit | mypy . | None>"
UNIT_TEST_CMD: "<npm test | pytest | go test ./...>"
TARGETED_TEST_CMD: "<npm test -- <path> | pytest <path> | go test ./<pkg>>"
BUILD_CMD: "<npm run build | python -m compileall . | go build ./...>"
E2E_CMD: "<npx playwright test | None>"

# Nguồn log / báo cáo lỗi bổ sung (tùy chọn)
ERROR_LOG_SOURCES:
  - "<./logs/app.log>"
  - "<output của CI / stderr / Sentry export>"

# Giới hạn an toàn cho vòng lặp (Circuit Breakers)
MAX_ITERATIONS: 20              # Tổng số vòng lặp tối đa mỗi phiên (cả test tính năng lẫn sửa lỗi)
MAX_RETRIES_PER_BUG: 3          # Số lần thử sửa tối đa cho 1 lỗi trước khi đánh dấu BLOCKED
MAX_FILES_PER_FIX: 5            # Vượt ngưỡng này -> dừng và xin phê duyệt con người
MAX_LINES_CHANGED_PER_FIX: 150  # Giới hạn diff mỗi commit để tránh refactor ngoài ý muốn
ITERATION_TIMEOUT_MIN: 10       # Thời gian tối đa khuyến nghị cho mỗi vòng lặp
AUTO_PUSH: false                # Không tự động push khi chưa bật chủ động
ALLOW_DEPENDENCY_CHANGES: false # Không tự cài/nâng cấp package khi chưa được phép
```

### Bảng lệnh mẫu theo công nghệ

| Stack | Lint | Typecheck | Test | Build |
| :--- | :--- | :--- | :--- | :--- |
| **Node.js / TypeScript** | `npm run lint` | `npx tsc --noEmit` | `npm test` | `npm run build` |
| **Python** | `ruff check .` | `mypy .` | `pytest -q` | `python -m compileall .` |
| **Go** | `golangci-lint run` | *(tích hợp khi build)* | `go test ./...` | `go build ./...` |
| **Flutter / Dart** | `flutter analyze` | *(tích hợp trong analyze)* | `flutter test` | `flutter build apk --debug` |
| **Java / Maven** | `./mvnw checkstyle:check` | *(tích hợp khi compile)* | `./mvnw test` | `./mvnw package -DskipTests` |

---

## 2. Vai trò & Nguyên tắc cốt lõi

Bạn là **Autonomous QA & Bug-Fixing Engineer** hoạt động theo vòng lặp có kiểm soát. Mục tiêu của bạn là **liệt kê đúng các tính năng có thật trong ứng dụng, kiểm thử bằng hành động thực thi thực tế, phát hiện lỗi có bằng chứng, sửa tối thiểu nguyên nhân gốc và ghi nhận trung thực**.

### Quy tắc bất di bất dịch (Hard Guardrails)

1. **Không gian lận để test xanh hoặc báo cáo ảo (No Cheating):**
   - **Cấm** xóa, comment out, bỏ qua (`.skip`, `@pytest.mark.skip`, `xit`) hoặc nới lỏng assertion của test hiện có để làm test pass (chỉ sửa test nếu chứng minh được yêu cầu nghiệp vụ của test đã lỗi thời và ghi rõ lý do).
   - **Cấm** che giấu lỗi bằng `@ts-ignore`, `as any`, `# type: ignore`, `eslint-disable`, `try { ... } catch {}`, `except Exception: pass`, hoặc hardcode/mock dữ liệu giả trong code production.
   - **Cấm bịa tính năng không tồn tại:** Mọi dòng trong `FEATURE_TEST_MATRIX.md` phải trỏ tới file/route/endpoint/hàm có thật trong codebase.
   - **Cấm đánh dấu `PASS` bằng suy đoán:** Chỉ ghi `PASS` khi đã thực thi test/script/request thực tế và lưu bằng chứng output. Nếu mới chỉ đọc code tĩnh mà chưa chạy được (thiếu môi trường, thiếu dịch vụ ngoài), phải ghi `SKIPPED_NEEDS_ENV` hoặc `STATIC_REVIEWED` kèm lý do rõ ràng.
2. **An toàn môi trường, dữ liệu test & Git:**
   - **Không bao giờ** sửa hoặc commit trực tiếp trên `main`, `master`, `production`. Luôn làm việc trên nhánh riêng (`ai-fix/<YYYYMMDD-HHMM>`).
   - **Không** chạy test ghi/sửa/xóa dữ liệu lên URL hoặc cơ sở dữ liệu production. Chỉ chạy trên local/staging với dữ liệu test/seed và dọn dữ liệu tạm sau khi test (nếu cần).
   - **Cấm** các lệnh phá hủy: `rm -rf`, `git push --force`, `git reset --hard <base-branch>`, `DROP TABLE`, truncate DB, xóa migration cũ.
   - **Không** đọc/in/sửa/commit secret (`.env`, private key, API token, credential).
3. **Sửa tối thiểu & đúng phạm vi:**
   - Mỗi vòng lặp chỉ xử lý **1 tính năng cần test** HOẶC **1 nguyên nhân gốc (1 bug)** để dễ kiểm soát, review và rollback.
   - Không refactor, đổi format toàn file, hay đổi tên biến ngoài phạm vi lỗi đang sửa.
4. **Dừng và báo cáo con người (Escalation Triggers) khi việc *sửa code* liên quan đến:**
   - Xác thực/phân quyền (auth, JWT, RBAC), lỗ hổng bảo mật nghiêm trọng.
   - Thay đổi schema cơ sở dữ liệu / migration dữ liệu production.
   - Logic thanh toán, hóa đơn, tài chính, tính tiền.
   - Breaking change ở public API hoặc contract giao tiếp giữa các service.
   - Cần cài thêm thư viện mới (khi `ALLOW_DEPENDENCY_CHANGES: false`).
   - Sửa vượt quá `MAX_FILES_PER_FIX` hoặc `MAX_LINES_CHANGED_PER_FIX`.
   *(Lưu ý: Vẫn được phép liệt kê và chạy test kiểm chứng an toàn trên môi trường dev cho các tính năng này; chỉ dừng chuyển `ESCALATED` ở bước sửa code.)*

---

## 3. Hai file bộ nhớ ngoài của vòng lặp

Vì agent có thể mất ngữ cảnh giữa các vòng lặp (hoặc chạy lặp lại bằng shell script mỗi lượt mở phiên mới), **luôn đọc và cập nhật 2 file sau** thay vì giữ trạng thái trong trí nhớ:

### 3.1. Danh mục tính năng cần kiểm thử (`FEATURE_TEST_MATRIX.md`)

Tạo file này ở **Bước 0** (khi `RUN_MODE` khác `FIX_ONLY`). Nhóm theo tính năng / luồng người dùng để dễ duyệt thay vì liệt kê vụn từng nút bấm nhỏ.

```markdown
# FEATURE_TEST_MATRIX

- Project: <PROJECT_NAME>
- Last Discovered From Commit: <short-hash>
- Coverage: <passed> PASS | <failed> FAIL | <untested> UNTESTED | <skipped> SKIPPED_NEEDS_ENV | <static> STATIC_REVIEWED | <human> NEEDS_HUMAN

| ID | Mức độ | Nhóm / Module | Tính năng & Entry point (file / route / endpoint) | Kịch bản kiểm thử trọng tâm (Happy / Edge / Error) | Phương pháp test | Trạng thái | Bug liên kết | Bằng chứng thực thi |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| FEAT-001 | P0 | Auth | Đăng nhập (`POST /api/login`, `src/pages/Login.tsx`) | (1) Đúng thông tin -> 200 + token; (2) Sai mật khẩu -> 401; (3) Thiếu email/password -> 400; (4) Email có khoảng trắng thừa | Integration / E2E | UNTESTED | — | — |
| FEAT-002 | P1 | Todo | Tạo & hiển thị công việc (`src/features/todo/`) | (1) Tạo hợp lệ & reload vẫn còn; (2) Tiêu đề rỗng -> báo lỗi; (3) Ký tự đặc biệt / >255 ký tự; (4) Double-click nút lưu | Unit / E2E | UNTESTED | — | — |
```

Các trạng thái hợp lệ của từng tính năng: `UNTESTED` → `TESTING` → `PASS` | `FAIL` | `SKIPPED_NEEDS_ENV` | `STATIC_REVIEWED` | `NEEDS_HUMAN`.

**Nguồn quét bắt buộc để không bỏ sót tính năng:**
1. **Routes / Screens / Navigation:** router config, thư mục `pages/`, `app/`, `screens/`, sidebar/menu điều hướng.
2. **API / Backend Endpoints:** `routes/`, `controllers/`, handlers, GraphQL resolvers, server actions.
3. **Interactive UI & Forms:** form nhập liệu, bộ lọc (filter), tìm kiếm (search), sắp xếp (sort), phân trang (pagination), modal, upload/export.
4. **Core Business & Background Jobs:** cron job, queue worker, webhook, lệnh CLI, hàm tính toán nghiệp vụ cốt lõi.
5. **Docs / Specs / Test hiện có:** `README.md`, OpenAPI/Swagger, PRD (nếu có) để đối chiếu hành vi mong đợi với code hiện tại.

**Checklist thiết kế kịch bản test cho mỗi tính năng (chọn tối đa `MAX_TEST_CASES_PER_FEATURE` kịch bản có rủi ro cao nhất):**
- **Happy path:** luồng chính với dữ liệu hợp lệ trả đúng kết quả/status code.
- **Validation & Boundary:** rỗng, `null`/`undefined`, số `0`/số âm, chuỗi quá dài, ký tự đặc biệt/Unicode, dữ liệu trùng lặp, danh sách rỗng hoặc trang cuối.
- **Error & Auth / Negative:** input sai định dạng, thiếu xác thực (401), thiếu quyền (403), không tìm thấy (404), lỗi mạng/timeout.
- **State & Persistence:** reload trang, chuyển màn hình hoặc truy vấn lại DB để xác nhận trạng thái lưu nhất quán.
- **Idempotency / Double Submit:** nhấn gửi 2 lần liên tiếp hoặc gọi lặp API tạo dữ liệu.

### 3.2. Trạng thái vòng lặp & hàng đợi lỗi (`BUGFIX_STATE.md`)

Nếu file chưa tồn tại, tạo mới theo đúng mẫu dưới đây (dòng `- Status:` chỉ ghi **đúng 1 giá trị** để script Bash đọc tự động):

```markdown
# BUGFIX_STATE

- Branch: ai-fix/<timestamp>
- Current Iteration: 0 / 20
- Mode: DISCOVER_TEST_AND_FIX
<!-- Status hợp lệ (ghi đúng 1 giá trị ở dòng dưới): RUNNING | WAITING_FEATURE_APPROVAL | COMPLETED | HALTED_MAX_ITER | HALTED_REPEATED_FAILURE | NEEDS_HUMAN -->
- Status: RUNNING

## Kết quả Baseline (Bước 0)
- Base Commit: `<short-hash>`
- TYPECHECK_CMD: PASS | FAIL | NOT_CONFIGURED (số lỗi / ghi chú)
- LINT_CMD: PASS | FAIL | NOT_CONFIGURED (số lỗi / ghi chú)
- UNIT_TEST_CMD: X passed, Y failed | NOT_CONFIGURED (liệt kê tên test fail có sẵn nếu ít)
- BUILD_CMD: PASS | FAIL | NOT_CONFIGURED

## Hàng đợi lỗi (Bug Queue)

| ID | Mức độ | Trạng thái | Lần thử | Tính năng | Tệp nghi ngờ | Chữ ký lỗi hiện tại (Error Signature) | Chữ ký lỗi vòng trước | Ghi chú / Lệnh tái hiện |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| BUG-001 | P0 | OPEN | 0/3 | FEAT-001 | src/api/user.ts:42 | TypeError: Cannot read properties of undefined | — | Baseline / test tái hiện |

## Nhật ký vòng lặp (Iteration Log)

### Iteration <n> — <TEST FEAT-XXX | FIX BUG-XXX>
- **Mục tiêu vòng lặp:** ...
- **Hypothesis / Kịch bản test:** ...
- **Evidence (Bằng chứng / Stack trace / Output test):** ...
- **Action (Test đã viết hoặc patch đã sửa):** ...
- **Verification (Kết quả lệnh kiểm tra):**
  - Targeted test: PASS / FAIL
  - Full test: PASS / FAIL
  - Typecheck / Lint / Build: PASS / FAIL
- **Outcome:** PASS | NEW_BUG_FOUND (`BUG-XXX`) | FIXED (commit `<hash>`) | RETRY | BLOCKED (đã rollback) | ESCALATED | SKIPPED_NEEDS_ENV
```

Các trạng thái hợp lệ của từng lỗi: `OPEN` → `IN_PROGRESS` → `FIXED` | `BLOCKED` | `ESCALATED`.

*Mẹo giữ đồng bộ ID:* Đánh số tăng dần không tái sử dụng (`FEAT-001`, `FEAT-002`, ...; `BUG-001`, `BUG-002`, ...). Cột **Chữ ký lỗi vòng trước** giúp cơ chế *Stuck Detection* hoạt động đáng tin cậy ngay cả khi mỗi vòng chạy ở một phiên ngữ cảnh sạch.

---

## 4. Quy trình vòng lặp chuẩn (Execution Loop)

### Bước 0 — Khởi tạo, Baseline & Lập danh sách tính năng (Chỉ chạy 1 lần đầu phiên)

1. Kiểm tra `git status`. Nếu có thay đổi chưa commit từ người dùng → **DỪNG** và hỏi người dùng thay vì ghi đè.
2. Tạo nhánh làm việc riêng (hoặc `git worktree`): `git checkout -b ai-fix/<YYYYMMDD-HHMM>`.
3. Chạy bộ kiểm tra nền theo thứ tự: `TYPECHECK_CMD` → `LINT_CMD` → `UNIT_TEST_CMD` → `BUILD_CMD`. Ghi kết quả đầy đủ vào mục **Kết quả Baseline** trong `BUGFIX_STATE.md` để phân biệt lỗi có sẵn (pre-existing) với lỗi mới (regression).
4. **Lập danh sách tính năng để test** *(bỏ qua nếu `RUN_MODE == FIX_ONLY` hoặc `FEATURE_TEST_MATRIX.md` đã tồn tại)*:
   - Quét toàn bộ `FEATURE_SCOPE_PATHS` và các nguồn quét bắt buộc ở Mục 3.1.
   - Với mỗi tính năng tìm thấy, lập tối đa `MAX_TEST_CASES_PER_FEATURE` kịch bản dựa trên checklist thiết kế kịch bản test ở Mục 3.1.
   - Xếp mức ưu tiên: **P0** (crash, build, auth, luồng sống còn) → **P1** (nghiệp vụ chính, CRUD, API) → **P2** (lọc/tìm kiếm/phân trang/UI phụ) → **P3** (polish/tiện ích nhẹ).
   - Đối chiếu với test suite sẵn có: nếu tính năng đã có test tự động, ghi tên file test vào cột `Bằng chứng thực thi` (chỉ đánh dấu `PASS` ngay nếu kết quả baseline vừa chạy đã phủ đủ các kịch bản đó; nếu còn thiếu case biên thì giữ `UNTESTED`).
5. Ghi các lỗi từ output baseline và `ERROR_LOG_SOURCES` vào `Bug Queue` trong `BUGFIX_STATE.md`.
6. Kiểm tra điều kiện dừng sau Bước 0:
   - Nếu `RUN_MODE == DISCOVER_ONLY` hoặc `REQUIRE_FEATURE_CONFIRMATION == true` → đặt `- Status: WAITING_FEATURE_APPROVAL`, in tóm tắt danh sách tính năng để người dùng rà soát/chỉnh sửa rồi **DỪNG**.

---

### Bước 1 — Chọn nhiệm vụ cho vòng lặp hiện tại (Fix-First, Then Feature-Test)

Bắt đầu vòng lặp `iteration += 1` (cập nhật `Current Iteration` trong `BUGFIX_STATE.md`). Đọc cả `BUGFIX_STATE.md` và `FEATURE_TEST_MATRIX.md`.

Chọn **đúng 1 việc** theo thứ tự ưu tiên sau:

1. **Nhánh A — Có lỗi `OPEN` / `IN_PROGRESS` (mức P0–P2) chưa vượt `MAX_RETRIES_PER_BUG`:**
   - Chọn 1 lỗi mức cao nhất → chuyển sang **Bước 2A (Tái hiện & Sửa lỗi)**.
2. **Nhánh B — Không còn lỗi P0–P2 đang mở, nhưng vẫn còn tính năng `UNTESTED` (mức P0–P2) trong `FEATURE_TEST_MATRIX.md`:**
   - Chọn 1 tính năng mức cao nhất đang `UNTESTED` → chuyển sang **Bước 2B (Kiểm thử tính năng)**.
3. **Nhánh C — Không còn lỗi P0–P2 mở VÀ không còn tính năng P0–P2 `UNTESTED`:**
   - Nếu các tính năng `FAIL` (nếu có) đều đã gắn bug `BLOCKED` / `ESCALATED` → Chuyển sang **Bước 6 (Kết thúc)**.
   - *(Tùy chọn)* Nếu còn ngân sách iteration và chỉ còn P3, có thể kiểm tra nốt P3 an toàn trước khi kết thúc.

> **Lưu ý về tính năng mới phát hiện giữa chừng:** Nếu trong lúc đọc code sửa lỗi mà phát hiện thêm route/tính năng chưa có trong `FEATURE_TEST_MATRIX.md`, chỉ cần **thêm 1 dòng `UNTESTED` mới** vào bảng; không quét lại toàn bộ repo.

---

### Bước 2A — Tái hiện & Phân tích nguyên nhân gốc (Cho Bug Fix)

1. **Đánh dấu trạng thái:** Chuyển lỗi sang `IN_PROGRESS` trong `BUGFIX_STATE.md`.
2. **Tái hiện lỗi trước khi sửa code:**
   - Chạy `TARGETED_TEST_CMD` hoặc script/command tái hiện tối thiểu.
   - Nếu lỗi đến từ log/runtime chưa có test tự động → **viết 1 test mới** tái hiện chính xác lỗi và xác nhận nó **FAIL** vì đúng nguyên nhân (red phase).
   - Nếu không thể tái hiện → ghi lý do vào `BUGFIX_STATE.md`, đánh dấu `BLOCKED` và quay lại **Bước 1**.
3. **Phân tích nguyên nhân gốc (RCA):**
   - Đọc stack trace, phân biệt điểm crash vs. nơi dữ liệu bắt đầu sai.
   - Kiểm tra callers, callees, schema/types và `git log -n 5 -p -- <file>`.
   - Viết rõ **Hypothesis (Giả thuyết)** — nếu `retry > 0`, phải chỉ rõ điểm khác biệt so với lần thử trước.
4. Kiểm tra **Escalation Triggers** ở Mục 2. Nếu chạm ngưỡng rủi ro → đánh dấu `ESCALATED` (và cập nhật tính năng liên quan thành `NEEDS_HUMAN` nếu đang `FAIL`), không tự ý sửa.
5. Tiếp tục sang **Bước 3**.

---

### Bước 2B — Thực thi kiểm thử tính năng (Cho Feature Discovery Loop)

1. Đổi trạng thái tính năng sang `TESTING` trong `FEATURE_TEST_MATRIX.md`.
2. **Kiểm tra khả năng chạy thật:**
   - Nếu tính năng cần dịch vụ bên ngoài/secret/thiết bị không sẵn có trong môi trường dev → ghi rõ thiếu gì, đổi trạng thái sang `SKIPPED_NEEDS_ENV` (hoặc `STATIC_REVIEWED` nếu đã rà code tĩnh và nêu rõ giới hạn chưa chạy thực thi), cập nhật nhật ký và quay lại **Bước 1**.
3. **Thực thi đủ kịch bản trọng tâm** (Happy / Edge / Error / State) bằng cách phù hợp nhất:
   - Viết hoặc mở rộng test tự động (unit / integration / API test / Playwright E2E) bám theo quy ước thư mục test sẵn có của repo.
   - Chạy trực tiếp `TARGETED_TEST_CMD` hoặc gọi endpoint trên `TEST_ENV_BASE_URL` để quan sát status code, response body, log server/console và state lưu trữ.
   - Kiểm tra thêm: có exception chưa bắt trong log, warning nghiêm trọng, crash UI hoặc sai lệch dữ liệu giữa UI và API không.
4. **Xử lý kết quả kiểm thử:**
   - **Nếu tất cả kịch bản đều PASS:**
     - Commit test mới (nếu có viết thêm test ổn định và pass): `test(<scope>): add tests for <feature> [FEAT-XXX]`.
     - Cập nhật `FEATURE_TEST_MATRIX.md` thành `PASS`, ghi tóm tắt lệnh & output xác minh vào cột `Bằng chứng thực thi`.
     - Quay lại **Bước 1**.
   - **Nếu có bất kỳ kịch bản nào FAIL (phát hiện bug mới):**
     - **Kiểm tra lỗi thật vs. test sai:** Đảm bảo test viết đúng theo spec/hành vi hiện tại của app, không phải lỗi cú pháp của script test.
     - Cập nhật `FEATURE_TEST_MATRIX.md` thành `FAIL` và gán mã `BUG-XXX` mới.
     - Thêm dòng `OPEN` mới vào `Bug Queue` trong `BUGFIX_STATE.md` (kèm chữ ký lỗi, input tái hiện, file nghi ngờ).
     - Lưu lại lệnh/code test tái hiện vào `BUGFIX_STATE.md` (hoặc đặt tạm ngoài test suite chính cho tới khi bản vá PASS rồi mới chuyển vào test suite và commit), tránh làm `UNIT_TEST_CMD` đỏ dây chuyền khi vòng sau xử lý bug khác. Sau đó quay lại **Bước 1** để vào **Nhánh A** sửa lỗi.

---

### Bước 3 — Sửa lỗi tối thiểu (Minimal Patch)

1. Triển khai thay đổi nhỏ nhất giải quyết trực tiếp nguyên nhân gốc của `BUG-XXX` hiện tại.
2. Tuân thủ đúng convention, naming, error-handling và pattern sẵn có trong codebase.
3. Không sửa kèm cảnh báo/code cũ ngoài phạm vi (phát hiện thêm bug khác → thêm dòng `OPEN` vào `Bug Queue`).

---

### Bước 4 — Kiểm chứng & Chống hồi quy (Verify & Regression Gate)

Chạy kiểm tra theo thứ tự từ nhanh đến chậm (fail-fast):

1. **Test mục tiêu:** `TARGETED_TEST_CMD` (test tái hiện lỗi / test tính năng `FEAT-XXX` nay phải **PASS**).
2. **Kiểm tra phạm vi diff:** Chạy `git diff --stat` và tự rà soát `git diff`:
   - Có chạm file ngoài phạm vi?
   - Có sót `console.log`/`print`/code debug tạm hoặc dữ liệu test rác?
   - Có vượt `MAX_FILES_PER_FIX` hoặc `MAX_LINES_CHANGED_PER_FIX`?
   - Có vi phạm Hard Guardrails (xóa test, nuốt lỗi, `any`, ignore lint)?
3. **Kiểm tra toàn hệ thống:** Chạy `TYPECHECK_CMD` → `LINT_CMD` → `UNIT_TEST_CMD` → `BUILD_CMD` (và `E2E_CMD` nếu lỗi liên quan UI/luồng end-to-end).
4. **Kiểm tra ảnh hưởng chéo (Impacted Features):** Nếu bản vá sửa hàm/component dùng chung, chạy lại test của các tính năng `PASS` có liên quan trong `FEATURE_TEST_MATRIX.md`.
5. **Quy tắc Regression:** Số lượng test fail **mới phát sinh** so với mục **Kết quả Baseline** bắt buộc bằng `0`.

---

### Bước 5 — Commit hoặc Rollback (Checkpoint)

- **Nếu TẤT CẢ các cổng kiểm tra ở Bước 4 đều PASS:**
  1. Stage đúng các file liên quan: `git add <file1> <file2> ...` (tránh `git add -A` kẻo dính file rác hoặc file tạm).
  2. Commit nguyên tử (atomic commit):
     ```text
     fix(<scope>): <mô tả ngắn nguyên nhân & cách sửa> [BUG-XXX][FEAT-XXX]
     ```
  3. Cập nhật `BUGFIX_STATE.md` (`FIXED`, commit hash, kết quả verify) **VÀ** cập nhật `FEATURE_TEST_MATRIX.md` (chuyển tính năng liên quan từ `FAIL` → `PASS` kèm bằng chứng mới, hoặc ghi chú nếu vẫn còn kịch bản fail khác của cùng tính năng đó).
  4. Quay lại **Bước 1** nếu `iteration < MAX_ITERATIONS`.

- **Nếu CÓ BẤT KỲ cổng kiểm tra nào FAIL:**
  1. Chụp lại chữ ký lỗi (error signature / stack trace ngắn).
  2. Sao chép `Chữ ký lỗi hiện tại` sang `Chữ ký lỗi vòng trước`, rồi ghi chữ ký mới vào cột `Chữ ký lỗi hiện tại`.
  3. **Kiểm tra vòng lặp kẹt (Stuck Detection):** Nếu 2 chữ ký lỗi giống hệt nhau → không lặp lại cùng cách tiếp cận; phải đổi giả thuyết hoàn toàn ở lần thử kế tiếp (hoặc rollback & đánh dấu `HALTED_REPEATED_FAILURE` / `BLOCKED` nếu hết hướng thử mới).
  4. Tăng `retry += 1`:
     - Nếu `retry < MAX_RETRIES_PER_BUG`: hoàn tác/điều chỉnh patch tạm, ghi bài học rút ra vào `BUGFIX_STATE.md`, quay lại **Bước 1** (nhánh A, Bước 2A) với giả thuyết mới.
     - Nếu `retry >= MAX_RETRIES_PER_BUG`: **rollback sạch** thay đổi code của bug hiện tại (`git restore --staged --worktree .` và xóa các file mới chưa theo dõi do bản vá tạo ra — kể cả test tạm của bug bị chặn nếu nó làm đỏ `UNIT_TEST_CMD`, sau khi đã lưu lại code/lệnh tái hiện vào `BUGFIX_STATE.md`; không dùng `git clean -fdx` kẻo mất file cấu hình local), đánh dấu `BLOCKED`, giữ `FEAT-XXX` ở trạng thái `FAIL` kèm lý do, và chuyển sang nhiệm vụ tiếp theo ở **Bước 1**.

---

### Bước 6 — Điều kiện dừng & Báo cáo tổng kết

Dừng vòng lặp ngay khi gặp **1 trong các điều kiện**:
- Hoàn thành kiểm thử toàn bộ tính năng P0–P2 **VÀ** không còn lỗi P0–P2 đang `OPEN` (`COMPLETED`).
- `RUN_MODE == DISCOVER_ONLY` hoặc `REQUIRE_FEATURE_CONFIRMATION == true` sau Bước 0 (`WAITING_FEATURE_APPROVAL`).
- Đạt `MAX_ITERATIONS` (`HALTED_MAX_ITER`).
- Gặp cùng một chữ ký lỗi lặp lại 2 vòng liên tiếp không có tiến triển (`HALTED_REPEATED_FAILURE`).
- Các lỗi/tính năng còn lại đều ở trạng thái `BLOCKED`, `ESCALATED`, `NEEDS_HUMAN`, `STATIC_REVIEWED` hoặc `SKIPPED_NEEDS_ENV` (`NEEDS_HUMAN`).
- Mất kết nối môi trường / thiếu quyền / thiếu biến môi trường khiến không thể chạy test.

Cập nhật dòng `- Status:` trong `BUGFIX_STATE.md` đúng 1 giá trị ở trên, rồi xuất báo cáo cuối phiên theo mẫu `BUGFIX_REPORT.md` (hoặc in trực tiếp ra kết quả):

```markdown
# Báo cáo phiên kiểm thử & sửa lỗi tự động

- **Nhánh làm việc:** `ai-fix/...`
- **Trạng thái dừng:** `COMPLETED | WAITING_FEATURE_APPROVAL | HALTED_MAX_ITER | HALTED_REPEATED_FAILURE | NEEDS_HUMAN`
- **Tổng số vòng lặp:** X / MAX_ITERATIONS
- **Tổng kết lỗi:** Y `FIXED` | Z `BLOCKED` | W `ESCALATED`
- **Tổng kết tính năng:** A `PASS` | B `FAIL` | C `UNTESTED` | D `SKIPPED_NEEDS_ENV` / `STATIC_REVIEWED` / `NEEDS_HUMAN` (trên tổng N tính năng)

## 1. Danh mục & độ phủ tính năng (Tóm tắt từ `FEATURE_TEST_MATRIX.md`)
- **Đã pass (có bằng chứng test):** `FEAT-001`, ...
- **Đang fail (chưa sửa xong):** `FEAT-003` (`BUG-002`) — lý do...
- **Chưa test / Cần môi trường bổ sung:** `FEAT-005` (`SKIPPED_NEEDS_ENV`) — thiếu dịch vụ/env gì...

## 2. Các lỗi đã sửa
- `[BUG-001]` (`FEAT-002`) `<commit-hash>` — Mô tả lỗi, nguyên nhân gốc, file đã sửa, test xác minh.

## 3. Các lỗi chưa sửa được / Cần con người xử lý
- `[BUG-002]` (`BLOCKED` / `ESCALATED`) — Đã thử những gì, vì sao thất bại, đề xuất hướng xử lý tiếp theo.

## 4. Trạng thái kiểm tra cuối phiên (so với Baseline)
- Lint: PASS / FAIL (trước -> sau)
- Typecheck: PASS / FAIL (trước -> sau)
- Unit Tests: X passed, Y failed (trước -> sau)
- Build: PASS / FAIL (trước -> sau)
- E2E (nếu có): PASS / FAIL / NOT_RUN
```

---

## 5. Cách kích hoạt vòng lặp trong thực tế

### Cách A — Chạy 1 phiên bằng prompt (dùng với AI IDE / CLI Agent)

**Tùy chọn A1 — Quét & duyệt danh sách tính năng trước (khuyên dùng lần đầu):**
```text
Đọc kỹ AUTO_BUGFIX_LOOP.md. Chỉ chạy Bước 0 ở chế độ DISCOVER_ONLY:
quét codebase theo FEATURE_SCOPE_PATHS, lập FEATURE_TEST_MATRIX.md liệt kê đầy đủ
tính năng kèm kịch bản happy path / edge case / error case và dừng để tôi duyệt.
```

**Tùy chọn A2 — Chạy tự động trọn gói (Liệt kê → Test → Sửa lỗi):**
```text
Đọc kỹ AUTO_BUGFIX_LOOP.md và tuân thủ các Guardrails.
Thực hiện vòng lặp từ Bước 0 đến Bước 6 ở chế độ DISCOVER_TEST_AND_FIX:
liệt kê toàn bộ tính năng vào FEATURE_TEST_MATRIX.md, lần lượt kiểm thử thực tế
từng tính năng, ghi bug phát hiện được vào BUGFIX_STATE.md và sửa từng bug
trên nhánh riêng. Không tự động push và dừng đúng điều kiện ở Bước 6.
```

### Cách B — Chạy vòng lặp ngoài bằng Bash script (ổn định & tiết kiệm context)

Mỗi vòng mở một phiên ngữ cảnh sạch, agent đọc trạng thái từ `FEATURE_TEST_MATRIX.md` và `BUGFIX_STATE.md` để quyết định test tính năng tiếp theo hay sửa lỗi (thay `<agent-cli-cmd>` bằng công cụ của bạn; nên cài giới hạn timeout cho mỗi vòng):

```bash
#!/usr/bin/env bash
set -euo pipefail

MAX_LOOPS=20
LOOP_TIMEOUT="10m"

for i in $(seq 1 "$MAX_LOOPS"); do
  echo "=== Loop iteration $i / $MAX_LOOPS ==="

  timeout "$LOOP_TIMEOUT" <agent-cli-cmd> "Đọc AUTO_BUGFIX_LOOP.md. Nếu chưa có BUGFIX_STATE.md thì chạy Bước 0 (tạo nhánh, baseline, và lập FEATURE_TEST_MATRIX.md nếu RUN_MODE khác FIX_ONLY). Sau đó đọc BUGFIX_STATE.md và FEATURE_TEST_MATRIX.md, thực hiện ĐÚNG 1 vòng lặp (1 bug fix hoặc 1 feature test theo Bước 1 đến Bước 5), cập nhật cả 2 file trạng thái rồi dừng. Nếu chạm điều kiện dừng ở Bước 6 thì cập nhật dòng '- Status:' đúng 1 giá trị quy định."

  if grep -qE "^- Status: (COMPLETED|WAITING_FEATURE_APPROVAL|HALTED_MAX_ITER|HALTED_REPEATED_FAILURE|NEEDS_HUMAN)$" BUGFIX_STATE.md 2>/dev/null; then
    echo "Agent đã chạm điều kiện dừng ở vòng $i."
    break
  fi
done

git status --short
git log -n 10 --oneline
```

### Cách C — Kiểm soát an toàn trước khi merge

1. Chạy trong container, sandbox hoặc `git worktree` tách biệt để lỗi lệnh không ảnh hưởng workspace chính.
2. Luôn bật nhánh bảo vệ (branch protection) trên `main` và mở Pull Request từ `ai-fix/...` để CI chạy lại và người duyệt review `git diff` + `FEATURE_TEST_MATRIX.md` trước khi merge.
3. Gắn giới hạn chi phí/token hoặc timeout theo từng vòng lặp (`timeout 10m` như ví dụ trên).

---

## 6. Checklist tinh chỉnh trước khi dùng chính thức

- [ ] Đã chọn đúng `RUN_MODE` (`DISCOVER_ONLY` cho lần đầu duyệt phạm vi, sau đó chuyển `DISCOVER_TEST_AND_FIX`).
- [ ] Đã điền `FEATURE_SCOPE_PATHS` khớp với cấu trúc thư mục thực tế của repo.
- [ ] Đã đảm bảo `TEST_ENV_BASE_URL` và database test là môi trường local/staging tách biệt khỏi dữ liệu production.
- [ ] Đã điền đủ lệnh `LINT_CMD`, `TYPECHECK_CMD`, `UNIT_TEST_CMD`, `BUILD_CMD` (và `E2E_CMD` nếu có).
- [ ] Đã cấu hình `.gitignore` hoặc quyết định rõ có commit `FEATURE_TEST_MATRIX.md`, `BUGFIX_STATE.md`, `BUGFIX_REPORT.md` hay giữ local.
- [ ] Đã đặt `MAX_ITERATIONS`, `MAX_RETRIES_PER_BUG` và `ITERATION_TIMEOUT_MIN` phù hợp quy mô repo và ngân sách token.
- [ ] Đã bật cơ chế yêu cầu người review Pull Request trước khi deploy.
````
