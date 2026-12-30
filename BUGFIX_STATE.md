# BUGFIX_STATE

- Branch: ai-fix/20261230-2044
- Current Iteration: 0 / 20
- Mode: DISCOVER_TEST_AND_FIX
<!-- Status hợp lệ (ghi đúng 1 giá trị ở dòng dưới): RUNNING | WAITING_FEATURE_APPROVAL | COMPLETED | HALTED_MAX_ITER | HALTED_REPEATED_FAILURE | NEEDS_HUMAN -->
- Status: RUNNING

## Kết quả Baseline (Bước 0)
- Base Commit: `90163a4`
- TYPECHECK_CMD: PASS (`cd D:\math3d-studio\frontend && npx.cmd tsc --noEmit`, 0 errors; lưu ý PowerShell 5.1 chặn `npx.ps1`, dùng `npx.cmd`)
- LINT_CMD: NOT_CONFIGURED
- UNIT_TEST_CMD: 7 passed, 0 failed (`cd D:\math3d-studio\backend && .\.venv\Scripts\python.exe -m pytest -q`, 2 warnings sẵn có từ FastAPI/Starlette `TestClient` và `SolutionStepDSL.construct`)
- BUILD_CMD: PASS (`cd D:\math3d-studio\frontend && npm.cmd run build`, `tsc -b && vite build` thành công, 2168 modules)

## Hàng đợi lỗi (Bug Queue)

| ID | Mức độ | Trạng thái | Lần thử | Tính năng | Tệp nghi ngờ | Chữ ký lỗi hiện tại (Error Signature) | Chữ ký lỗi vòng trước | Ghi chú / Lệnh tái hiện |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| BUG-001 | P0 | OPEN | 0/3 | FEAT-003, FEAT-004 | `backend/app/ai_router.py:113-170`, `backend/app/config.py` | `RC-1`: HTTP 503 `UNAVAILABLE` từ Gemini không retry/backoff, thiếu chuỗi fallback model (`gemini-3.5-flash`, `gemini-3.6-flash`) và thiếu overall AI deadline budget (`<= 45s`) | — | Live `TestClient` `POST /api/solve/image` gặp `HTTP 503 UNAVAILABLE` -> 502 ngay lần đầu; tuần tự nhiều provider có thể vượt timeout 65s |
| BUG-002 | P0 | OPEN | 0/3 | FEAT-003, FEAT-006 | `backend/app/safe_expr.py:42`, `backend/app/local_parser.py:21` | `RC-2`: `UnsafeExpressionError: Unknown symbols in function 'sqrtx': q, r, s, t` (HTTP 500) | — | Thay thế `"√"` -> `"sqrt"` thô biến `y = √x` thành `sqrtx`, `a√2` thành `asqrt2`; tái hiện qua `POST /api/solve/text` với `y = √x` |
| BUG-003 | P0 | OPEN | 0/3 | FEAT-003, FEAT-007 | `backend/app/local_parser.py:15-83` | `RC-3`: `UnsafeExpressionError: Cannot parse function 'x^2 - 2x và y = x': invalid syntax` (HTTP 500) + `"hình nón tròn xoay"` bị nhận nhầm là tích phân + thiếu nhánh Oxyz | — | `local_parser.py` check `"tròn xoay"` trước `"hình nón"`/`"hình trụ"`, regex `y = ...` không dừng trước từ nối tiếng Việt / `y =` kế tiếp |
| BUG-004 | P0 | OPEN | 0/3 | FEAT-003 | `backend/app/main.py:100-168`, `backend/app/cache.py` | `RC-4`: Retry loop fallthrough phát cảnh báo sai `"Chưa cấu hình API key AI..."` + `compile_dsl(local_dsl)` không bọc `try/except` gây HTTP 500 + whitespace `problem_text` / `JSONDecodeError` + cache row hỏng | — | `solve_text` thoát vòng lặp retry khi AI lỗi validation rồi rơi xuống nhánh offline; cần `try/except` quanh `compile_dsl`, retry `ValueError`/`JSONDecodeError`, fail-soft `cache.get()` |
| BUG-005 | P0 | OPEN | 0/3 | FEAT-004 | `backend/app/main.py:173-207` | `RC-5`: `POST /api/solve/image` thiếu kiểm tra file rỗng (`0 bytes`), từ chối `application/octet-stream`/`image/jpg`, thiếu self-correction loop và rò rỉ raw Gemini JSON error ra banner UI | — | Upload ảnh drag-drop/curl `octet-stream` bị HTTP 400; lỗi OCR trả raw JSON `HTTP 503: {...}` thay vì thông báo tiếng Việt đã sanitize |
| BUG-006 | P0 | OPEN | 0/3 | FEAT-004 | `backend/app/ai_router.py:84-101, 143, 167-171` | `RC-6`: `KeyError`/`IndexError` trên `candidates[0].content.parts[0].text` khi response bị safety-block hoặc có thinking/multi-part; `_call_openai_compat` thiếu `_sanitize_error`; chưa unwrap `[ {...} ]` | — | Phản hồi Gemini có `thought: true` part hoặc bị block làm `parts[0]["text"]` crash; cần helper trích xuất parts an toàn và scrub toàn bộ secret |
| BUG-007 | P1 | OPEN | 0/3 | FEAT-006 | `backend/app/schemas.py:13-223`, `backend/app/math_kernel.py:293-715` | `RC-7`: Từ chối sai biến thể DSL hợp lệ từ AI (thiếu `"a"` mặc định, thứ tự constraint phụ thuộc điểm dẫn xuất, `length: null`, `[a, b]` bounds, `"triangle"`) + thiếu guard `r, h > 0` và eval phức `sqrt(x-1)` | — | `compile_solid_geometry` báo `Unknown symbols: a` hoặc `Base foot point 'H' not found`; `_safe_eval_func` chưa lọc phần ảo phức |
| BUG-008 | P0 | OPEN | 0/3 | FEAT-003, FEAT-004 | `frontend/src/api.ts:1-61` | `RC-8`: `fetch` không có `AbortController` timeout + `handleJson` ép `detail` array của FastAPI 422 thành `[object Object]` | — | Mạng treo khiến spinner quay vô hạn; FastAPI trả `detail: [{msg: ...}]` hiển thị `[object Object]` trên UI |
| BUG-009 | P0 | OPEN | 0/3 | FEAT-003, FEAT-004, FEAT-009 | `frontend/src/components/SidebarLeft.tsx:98-127`, `frontend/src/store.ts`, `frontend/src/App.tsx:157-169`, `frontend/src/components/PanelRight.tsx:86-90` | `RC-9`: Submit `< 3` ký tự im lặng; ở `770x770` error banner `z-20` bị che sau drawer `z-40`; `warning` ẩn trong `PanelRight`; thiếu check `> 8MB` client-side, `Ctrl+Enter` và stale request guard | — | Tái hiện trên màn hình `< 1024px`: mở drawer gửi đề lỗi không thấy banner lỗi vì drawer `z-40` đè lên banner `z-20` |
| BUG-010 | P1 | OPEN | 0/3 | FEAT-005, FEAT-009, FEAT-010, FEAT-011 | `frontend/index.html`, `frontend/src/index.css`, `frontend/src/theme.ts`, `frontend/src/App.tsx`, `frontend/src/components/Modals.tsx`, `frontend/src/components/PanelRight.tsx`, `frontend/src/components/MathText.tsx`, `frontend/src/components/Scene3D.tsx`, `frontend/src/components/ViewportHUD.tsx` | `R3`: Giao diện thiếu đồng bộ 3 theme (`Modals.tsx`, `index.html`, `dark:` Tailwind), `<span role="button">` lồng trong `<button>`, metric KaTeX thiếu scroll ngang, `SceneLegend` & `<Html distanceFactor={10}>` che hình 3D, HUD rườm rà ở `770x770` | — | Kiểm tra code tĩnh & kế hoạch verify Playwright 3 theme (`paper`, `chalkboard`, `studio`) x 2 viewport (`1440x900`, `770x770`) |

## Nhật ký vòng lặp (Iteration Log)

### Iteration 0 — Bước 0: Baseline & Lập FEATURE_TEST_MATRIX.md
- **Mục tiêu vòng lặp:** Tạo nhánh làm việc `ai-fix/20261230-2044`, chạy kiểm tra baseline, kiểm kê tính năng vào `FEATURE_TEST_MATRIX.md` và khởi tạo `BUGFIX_STATE.md`.
- **Hypothesis / Kịch bản test:** Thiết lập đường chuẩn để phân biệt lỗi có sẵn (RC-1..RC-9, R3) với regression mới khi sửa từng bug ở các vòng lặp tiếp theo.
- **Evidence (Bằng chứng / Stack trace / Output test):**
  - `npx.cmd tsc --noEmit` -> exit 0 (0 errors)
  - `.\.venv\Scripts\python.exe -m pytest -q` -> `7 passed, 2 warnings in 6.54s`
  - `npm.cmd run build` -> exit 0 (`2168 modules transformed`, `built in 5.26s`)
  - Live `TestClient` RCA từ `SPEC.md`: xác nhận `RC-1`..`RC-9` và audit UI/UX `R3`.
- **Action (Test đã viết hoặc patch đã sửa):** Tạo `FEATURE_TEST_MATRIX.md` (11 tính năng `FEAT-001`..`FEAT-011`) và `BUGFIX_STATE.md` (10 bug `BUG-001`..`BUG-010`).
- **Verification (Kết quả lệnh kiểm tra):**
  - Targeted test: NOT_RUN (Baseline only)
  - Full test: PASS (`7 passed`)
  - Typecheck / Lint / Build: Typecheck PASS / Lint NOT_CONFIGURED / Build PASS
- **Outcome:** PASS (Bước 0 hoàn tất, sẵn sàng sang Bước 1)
