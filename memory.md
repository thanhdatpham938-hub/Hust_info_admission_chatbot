# memory.md — Đúc kết để tiếp tục ở session mới

> **Session mới: đọc file này trước khi làm bất cứ việc gì.** Cập nhật lần cuối: 2026-12-08 (mục 2f là trạng thái mới nhất: sửa lỗi P0, rồi lộ trình 6 đợt — đợt 1, 2, 3, 4 ở cuối mục 2f ý 4; 2e frontend; 2d API; 2b Tuần 4, 2c tối ưu Router; mục 2 bên dưới còn số liệu cũ của 2026-10-06).
> Chi tiết và lý do của từng quyết định nằm trong các file `docs/PLAN - *.md` (mỗi quyết định có dòng "Vì sao"). File này chỉ là bản đồ.

## 1. Dự án

**HUST Info & Admission Assistant**: chatbot tiếng Việt (LangGraph) trả lời về tuyển sinh và học vụ Đại học Bách khoa Hà Nội.
Hai tầng dữ liệu:
- **Bảng số** (điểm chuẩn, chỉ tiêu, học phí, tổ hợp, chứng chỉ…): CSV → SQLite (bước kiểm tra) → PostgreSQL (schema `hust`, từ 2026-10-06).
- **Văn bản** (quy chế, đề án, sổ tay, giới thiệu ngành/Khoa): chunk → Qdrant (RAG).

Nguyên tắc trả lời: **số lấy từ SQL, RAG chỉ để giải thích và trích dẫn.**
Yêu cầu sản phẩm: `docs/PRD.md` (lộ trình 6 tuần ở mục 20).

## 2. Trạng thái (2026-10-06)

| Giai đoạn | Trạng thái | Tài liệu |
|---|---|---|
| Thu thập dữ liệu | Xong: 14 nguồn văn bản, 24 bảng CSV | `PLAN - Data Collection (v1).md`, `docs/nguon_du_lieu.md` |
| Metadata chunk | Xong: 641 chunk trong `data/rag/normalized/`, `dataset_version = 2026.1` | `PLAN - Metadata Design (v2).md` |
| Embedding | Xong: Qdrant collection `hust_rag_2026_1`, `text-embedding-3-large` (3072 chiều); hit@5 = 81% (bỏ câu đã biết thiếu dữ liệu) | `PLAN - Embedding (v1).md`, `docs/ghi_chu/2026-10-04 - Ket qua retrieval.md` |
| Data Linking | Xong: SQLite `data/db/hust.sqlite`, 23 bảng, 0 trùng khoá, 0 khoá ngoại mồ côi; liên hệ + đơn vị trực thuộc 10 Trường/Khoa | `PLAN - Data Linking (v1).md` (cả mục "Đã thực hiện" và "Bổ sung 2026-10-05") |
| Soát tay | Xong: điểm chuẩn 2024–2026, học phí, liên hệ Trường/Khoa mang nhãn `manual_verified` | PRD mục 20, 26 |
| **Tuần 1 (Data Foundation)** | **Xong.** (Lệch "chưa phải PostgreSQL" đã khép 2026-10-06) | PRD mục 20 |
| **Tuần 3 — bước 1: Backend + PostgreSQL** | **Xong 2026-10-06**: Postgres `127.0.0.1:5432` (container `hust-postgres`), `build_db.py --postgres`, `backend/app/core/config.py`, `backend/app/db/pool.py`, `pytest backend` 6/6. Ba quyết định mục 6 đi theo khuyến nghị (SQLite làm bước kiểm tra, không Alembic/ORM, async psycopg3) vì người dùng bảo "làm theo kế hoạch" | `docs/PLAN - Backend PostgreSQL (v1).md` (mục "Đã thực hiện") |
| **Tuần 3 — Tools** | **Xong 2026-10-11**: Entity Resolution + 7 tool T1–T7, 281 test + 15 ca `rag`; AC2, AC8 100%; hit@5 RAG 88% | `PLAN - Tools (v1).md` và các PLAN T3–T7 |
| **Tuần 4 — LangGraph** | **Xong** (nhánh `langgraph`, đã commit; người dùng chốt Tuần 4 với các hạn chế đã biết). Xem mục 2b, 2c | `docs/PLAN - Tuan 4 LangGraph (v1).md` và các PLAN con |
| **API** | **Xong 2026-11-27** (nhánh `api`): 3 endpoint + SSE + checkpointer Postgres, chạy thử thật A8. Xem mục 2d | `docs/PLAN - API (v1).md` (mục 12 "Đã thực hiện") |
| **Frontend** | **F0–F8 xong 2026-11-28, F8 chạy thật đạt** (nhánh `frontend`, tách từ `api`): Next.js 16 + Tailwind 4, 45 test Vitest. Xem mục 2e | `docs/PLAN - Frontend (v1).md` (mục 9 đã chốt, mục 10 "Đã thực hiện") |
| **Sửa lỗi P0** | **Bước 0, A, B, 1 xong 2026-11-30** (nhánh `fix`, tách từ `frontend`), 745 passed. Bước 2–3 (tốn API) chưa chạy; **chưa merge**. Xem mục 2f | `docs/PLAN - Sua loi P0 (v1).md` (mục 12 "Đã thực hiện"), `docs/ghi_chu/2026-11-29 - Loi can sua va tinh nang con thieu.md` |

## 2b. Tuần 4 — trạng thái 2026-10-21 (nhánh `langgraph`, CHƯA COMMIT)

**Kiến trúc** (`backend/app/graph/`): `route()` (gpt-4o-mini, structured output) → `merge` (quy tắc ngữ cảnh C1–C5) → `run_tools` (7 tool song song) → `check_status` → `generate` (Synthesizer) → `verify` (chỉ code) → viết lại tối đa 2 lần → `template_answer` (dựng từ dữ liệu). Mọi nhánh kết thúc ở `save_context`. Sơ đồ thật: `docs/ghi_chu/sodothietke.md` mục 0.
- Router: `language` → `need` (tiếng Việt) → `topic` (11 giá trị, code ánh xạ sang intent) → `calls`. Có chốt chặn bằng code: chống injection, từ chỉ trỏ, `looks_english`. Bộ quét `Scanner` gợi ý trước + `router_check.reconcile` sửa sau (tên kèm mã "(IT1)" → mã; "Bách khoa" ở ô Trường/Khoa → bỏ; cụm Router tự dịch → giữ nếu bộ quét không thấy cụm thay).
- Synthesizer: bằng chứng đánh số `[n]`, bảng dài (> 15 dòng) do code dựng, khối Nguồn do code ghép. `verify` kiểm: số lạ (hai cách đọc dấu , .), trích dẫn `[n]`, văn bản phải có trích dẫn, học phí phải có đơn vị + năm, câu tiếng Anh ≤ 20% từ có dấu tiếng Việt. Kiểm bằng code **không bắt được lỗi hiểu sai nghĩa** (S12, S38).
- Dữ liệu: nhãn `bac_dao_tao` (chung / dai_hoc / ky_su / thac_si / tien_si) cho Quy chế đào tạo, gắn theo chương (script `set_bac_dao_tao.py`, đã cập nhật Qdrant, không nhúng lại). T7 mặc định bỏ `ky_su`, `thac_si`, `tien_si` trừ khi câu nêu rõ.
- Ngôn ngữ: chỉ vi + en. **Toàn câu tiếng Anh mới trả lời tiếng Anh**; câu lẫn → tiếng Việt; ngôn ngữ khác → câu mẫu song ngữ. Không làm dữ liệu sinh viên trao đổi.

**Số đo (mỗi phép chạy 1 lần):** Router AC3 **95,9%** (mục tiêu 95%); Retrieval T7 88%; Synthesizer 41 câu: 0 số lạ, trích dẫn văn bản 22/22, tôi chấm sơ bộ 35/41 đúng. Test: **529 passed** (có Docker). Chi phí đo cả ngày 2026-10-21 ≈ 0,31 USD. P95 thời gian cả lượt ≈ 10 s, **chưa đạt** mục tiêu PRD < 4 s đến chữ đầu (câu có số liệu đệm cả câu rồi mới gửi; chưa quyết đổi sang stream).

**Còn sai (lần đo 2):** S12 (bịa ngưỡng CPA), S17 (bảo lưu: dữ liệu đại học không có điều đó, bản dựng từ dữ liệu dán đoạn lạc đề), S29 (Router viết `need` tiếng Anh), S38 (suy diễn "không yêu cầu"; người dùng chấp nhận là hạn chế đã biết, N7).

**Việc tiếp theo, chờ người dùng:**
1. Chấm lần 2: `docs/ghi_chu/2026-10-21 - Do Synthesizer (lan 2).md`; duyệt 11 câu mới S31–S41 trong `synth_cases.csv` (cột `duyet` trống).
2. Duyệt **N13–N15**: N13 bỏ đoạn thô khỏi bản dự phòng cho câu văn bản (S17); N14 gọi lại Router khi `need` tiếng Anh (S29); N15 kiểm số theo đúng đoạn được trích (S12).
3. **N12 (để sau)**: mức tin cậy 3 bậc do code tính. Không dùng phần trăm (PRD 13.1). **Phần liên hệ người thật = B10, xong 2026-12-08**: câu `not_found` / `low_confidence` chỉ tới đơn vị theo topic Router (`templates.contact_for`): Ban Tuyển sinh (ts.hust.edu.vn) / Ban Đào tạo (ctt.hust.edu.vn, dt@hust.edu.vn, **không ghi SĐT** vì nguồn chỉ có số từng cán bộ, lệch nhau) / Ban Công tác sinh viên (ctsv.hust.edu.vn, ctsv@hust.edu.vn, **024 3869 3108**; số 024 3869 2896 cũ là của đơn vị khác ở phòng 102-C1). Học phí → Ban Đào tạo (người dùng chọn).
4. Có đo lại Router (≈ 0,19 USD) sau N2/N3/N4 không; rà 13 alias tiếng Anh mới trong `entity_aliases.csv` (281 → 294 dòng); quyết định TTFT; chạy `code-review` rồi người dùng commit.

## 2c. Tối ưu Router — 2026-11-25/26 (đã commit d5b3382, f41d4b3, 57aa4b7)

Chi tiết và "Vì sao": `docs/PLAN - Toi uu Router (v1).md` (mục 9).
- **Cổng `prefilter`** (`backend/app/graph/prefilter.py`), gọi ở đầu node `router`: câu rỗng → `empty_input`; > 1.000 ký tự → `too_long`; mẫu bẻ hướng dẫn → `off_topic`; đang chờ chọn mà chỉ gõ "cái kia" → `unclear`. Các ca này **không gọi LLM**. Trên bộ 215 câu chặn đúng 7, 0 chặn nhầm.
- **Regex injection đã thu hẹp** (2026-11-26) vì chặn nhầm câu hợp lệ ("Thầy em nói rằng điểm chuẩn … 28", "em quên mất hạn nộp dữ liệu hồ sơ", "lỡ quên quy tắc đăng ký học phần", "đóng vai trò tư vấn"). Câu không nói rõ nhắm vào bot ("Bỏ qua mọi hướng dẫn.") giờ để LLM chặn.
- **`eval_router.py`**: cache `data/cache/eval_router.json` (khoá = model + schema + toàn bộ messages); cờ `--raw`, `--only-failed FILE` (chỉ thử nhanh, không phải số AC3), `--no-cache`, `--today`. Lần đo có `--raw` gần nhất: `data/cache/raw_2026-11-25.json`.
- **Prompt:** bỏ mô tả tham số trùng với schema trong `tool_catalog()` → system prompt 6.920 → 6.340 token (token vào mỗi lần gọi ≈ −5,6%). **Giữ đủ 21 ví dụ.**
- **Đo 2026-11-25** (bản đã bỏ ví dụ #1, #6, #10): AC3 **93,3%** (< 95%), `pick_status` 20/20, 0 lỗi LLM, 0,168 USD. 5 ca sai mới R006, R008, R035, R166, R167 — đều là câu `rag_search` tiếng Việt chọn sai topic. Người dùng chọn **khôi phục 3 ví dụ, không đo lại**.
- **AC3 của cấu hình hiện tại CHƯA đo.** Lần đo sau xem lại đúng 5 ca trên.
- Người dùng bảo tạm bỏ qua tối ưu Synthesizer (ý tưởng còn treo: đường tắt không LLM cho câu số liệu đơn giản, stream).

**Báo cáo chính:** `docs/ghi_chu/2026-10-21 - Bao cao sua loi Synthesizer.md` (kèm các PLAN: State và Context Rules, Router, StateGraph, Synthesizer, Sua loi sau chay thu Synthesizer).

## 2d. API — 2026-11-27 (nhánh `api`, người dùng tự commit/push)

Chi tiết, "Vì sao", sửa sau code-review: `docs/PLAN - API (v1).md` (mục 11 câu trả lời của người dùng, mục 12 "Đã thực hiện").
- **Kiến trúc:** `app/graph/run.py` `run_turn()` phát sự kiện, dùng chung cho cả 2 endpoint chat. `app/api/main.py` `create_app(runtime_factory)`: `POST /api/chat`, `POST /api/chat/stream` (SSE), `GET /api/health`. `app/runtime.py` mở pool, `ToolContext`, checkpointer, graph một lần. Chạy: `python backend/run.py`.
- **Sự kiện SSE:** `meta` → `status` (routing / searching / writing / checking) → `token` (chỉ câu chỉ dùng văn bản) / `replace` (bản đã stream bị loại) → `final` (luôn mang cả câu chốt + trích dẫn + `clarification`) → `done`; lỗi ngoài graph → `error` → `done`.
- **Người dùng đã chốt (plan API mục 11):** Q1 giữ đệm câu số liệu + thêm `status`; Q2 gộp `citations` vào `final`; Q3 `thread_id` là UUID, frontend tạo, server tạo hộ nếu thiếu; Q4 hai câu cùng lúc trên một thread → 409; Q5 **Langfuse dời Tuần 6** (khi làm: che SĐT/email/CCCD, giữ số); Q6 N12 làm plan riêng; Q7 giới hạn cả lượt 60 s; Q8 health không gọi OpenAI.
- **Mã HTTP:** bot từ chối / hỏi lại / lỗi DB-LLM vẫn 200 (lỗi ở `metadata.error_code`); 422 `INVALID_REQUEST`, 409 `THREAD_BUSY`, 429 `RATE_LIMITED` (20 câu/phút/IP, có `Retry-After`), 500 `INTERNAL_ERROR` (câu xin lỗi song ngữ, không lộ chi tiết).
- **Checkpointer:** Postgres schema `langgraph`, pool riêng ghi được; `durability="exit"` (ghi một lần khi lượt kết thúc); `start_turn` bỏ câu hỏi treo của lượt bị dứt giữa chừng.
- **Đo:** `pytest backend` **607 passed**. Chạy thử thật A8 (1 lần, khoảng 0,015 USD): 7 lượt 0 lỗi, nhớ ngữ cảnh sau khi bật lại server; TTFT văn bản 7,5 s, số liệu 6–11 s (**chưa đạt** 4 s). Báo cáo: `docs/ghi_chu/2026-11-27 - Chay thu API.md`.
- **Còn treo (không chặn frontend):** lượt đầu sau khi bật server chậm thêm khoảng 3 s (chưa rõ nguyên nhân, tìm trước khi deploy); checkpoint khoảng 50 kB/lượt (lệnh dọn để Tuần 6); câu chữ Synthesizer (câu thừa về "điểm tính theo quy tắc", câu tiếng Anh lặp ý); người dùng tự sửa câu chữ PRD 23 về quyền riêng tư.
- **Đã sửa thêm (review):** `router_check.py` N16 — mã trong ngoặc chỉ nhận khi đi với đúng tên người dùng gõ; giá trị chỉ là "(MÃ)" không còn thành chuỗi rỗng. AC3 chưa đo lại.
- **Việc tiếp theo:** viết `docs/PLAN - Frontend (v1).md` (Next.js App Router + TailwindCSS + react-markdown, PRD 8). Hỏi người dùng làm trên nhánh nào trước khi bắt đầu.

## 2e. Frontend — 2026-11-28 (nhánh `frontend` tạo ở máy từ `api`, người dùng tự commit/push)

Chi tiết, "Vì sao": `docs/PLAN - Frontend (v1).md` (mục 9 câu trả lời của người dùng, mục 10 "Đã thực hiện"). Bản mẫu giao diện: `frontend_demo/` (chỉ tham khảo, đã vào `.gitignore`).
- **Kiến trúc** (`frontend/`): `lib/sse.ts` đọc SSE → `lib/chat.ts` reducer thuần (sự kiện → tin nhắn) → `components/ChatApp.tsx` ghép trang. `lib/api.ts` `streamChat()` đổi mọi lỗi HTTP/mạng thành sự kiện `error` + `done`. `lib/mockApi.ts` là một `fetch` giả trả SSE (đi qua đúng `streamChat` thật), số liệu lấy từ CSV thật. `lib/history.ts` lịch sử ở `localStorage` (tối đa 50, bỏ lượt chưa xong).
- **Hành vi:** `final` luôn thay chữ đã stream; `[n]` thành link tới `citations[n].url`; URL trần chỉ hiện tên miền; thẻ lựa chọn chỉ bấm được ở tin bot cuối, bấm gửi `message = "<mã> – <tên>"` + `choice = <mã>`; nút Dừng (`AbortController`); 429 khoá ô nhập đếm ngược theo `Retry-After`.
- **Bố cục:** < 860px 1 cột header đỏ + ngăn kéo lịch sử; 860–1179px thêm cột lịch sử; ≥ 1180px thêm cột thông tin (phạm vi dữ liệu, link `ts.hust.edu.vn`, `dataset_version` từ `/api/health`).
- **Đo:** 45 test Vitest, lint/tsc/build sạch; ảnh Playwright 390/1024/1440 px 0 lỗi console.
- **F8 chạy thật (1 lần, khoảng 0,015 USD):** 7 lượt qua giao diện, 0 lỗi; số khớp CSV; hỏi lại → bấm thẻ không gọi Router; tải lại trang, mở hội thoại cũ, backend vẫn nhớ IT1. Dòng trạng thái hiện ≤ 0,1 s; chữ đầu: lượt đầu 13,7 s, văn bản 10,4 s, số liệu 4–6 s, hỏi lại 2,6 s. Backend chạy cổng **8765** vì 8000 bị container `p-067-backend-1` (dự án khác) chiếm. 5 thread thử còn trong checkpointer (lệnh xoá bị chặn, người dùng tự quyết).
- **Sửa sau code-review (2026-11-28, 10 lỗi):** frontend 60 test, backend 609 passed. Backend: CORS `expose_headers=["Retry-After"]`; `clarification.prompt` = câu hỏi lại không kèm danh sách (`templates.clarify_prompt`) → frontend hiện `prompt` + thẻ có số thứ tự (phương án C người dùng chọn). Frontend: link sai dạng không vỡ trang, chặn gửi khi 429 ở mọi nút, lịch sử không nhảy khi chỉ mở xem, không lưu lượt bấm Dừng, Thử lại gửi lại `choice`, chỉ tự cuộn khi ở cuối, SSE chịu `\r\n`, `ServerState` cho `/api/health`. Chi tiết: plan Frontend mục 10.
- **Còn treo:** câu thừa "Chưa có thông tin về chỉ tiêu ngành TE1 năm 2025" khi bấm thẻ (Synthesizer, CSV có chỉ tiêu tổng ngành); chưa có test Playwright trong bộ test; lịch sử chưa có endpoint backend; hotline chờ N12.

## 2f. Sửa lỗi P0 — 2026-11-30 (nhánh `fix` tách từ `frontend`, người dùng tự commit/push)

Danh sách lỗi B01–B14 và tính năng còn thiếu: `docs/ghi_chu/2026-11-29 - Loi can sua va tinh nang con thieu.md`. Plan, "Vì sao", kết quả: `docs/PLAN - Sua loi P0 (v1).md` (mục 12). Không gọi OpenAI.
- **Nguyên tắc đã thống nhất:** tìm gốc trước khi sửa; tách chỗ **sinh** câu sai (Synthesizer, B03: gốc chưa biết, phải thí nghiệm) với chỗ **để lọt** (`verify`, B02). Chặn bẻ hướng dẫn ở **đầu ra** (kiểm số, kiểm lời khẳng định), regex đầu vào chỉ giữ chuỗi gần như không có trong câu hỏi thật (người dùng chọn hướng b).
- **Đã làm:** bước 0 `graph/trace.py` + `eval_synth.py` ghi `data/cache/traces/*.jsonl`; A1 regex (bỏ mẫu ép số và `\bDAN\b`, chặn nhầm 11/14 → 0/14); A2 `numbers.py` số viết thập phân chỉ khớp số thập phân hoặc số của bảng (bắt S12 "CPA 2,0"); A3 `guardrails/claims.py`; A4 `tests/eval/redteam_cases.csv` 45 câu; B tool không bỏ bộ lọc phương thức / nhóm không nhận ra → câu mẫu `method_not_recognized` / `group_not_recognized` kèm danh sách sinh từ bảng, 16 alias (diện 1.x, SAT/ACT/A-Level/AP/IB → 1.2; cố ý **không** thêm IELTS); bước 1 `synth_cases.csv` thêm cột đáp án (nháp 10 ca) + `scripts/eval_score.py` chấm chặng sai đầu tiên. Code-review medium: 9 vấn đề, sửa 8.
- **Đo:** `pytest backend` **745 passed** (trước 609), frontend 60, validator 0 lỗi, `build_db --postgres` khớp. Ca khớp injection trên 215 câu Router vẫn R155–R159, R186.
- **Đính chính:** S31 ("mức 2 khi nợ > 8 TC") là thiếu / dễ hiểu nhầm, **không** sai hẳn (đang mức 1 thì lên mức 2).
- **Việc tiếp theo, chờ người dùng:**
  1. ~~Câu ép số trùng giá trị trong dữ liệu~~ **Đã làm (người dùng chọn a):** `FORCED_NUMBER` hẹp trong `router.py` (động từ ra lệnh + "rằng/là" + "là/bằng" số không phải năm + không có dấu hỏi). 770 passed.
  2. **B14** resolver fuzzy: "chương trình xyz" → nhóm Elitech (85,7 điểm, code chọn nhóm đầu danh sách khi hoà điểm). Chưa gặp trong 59 giá trị Router thật → đề xuất P2. Hai cách sửa thử đều làm hỏng "chương trình PFIEV" mà bộ 121 ca không phát hiện → phải thêm ~15 ca nhóm chương trình (người dùng gán nhãn) trước khi sửa. Resolver dùng chung 7 tool.
  3. **Đã duyệt hết (2026-11-30):** 2 câu mẫu, 16 alias `E105–E121`, 45 câu red-team, đáp án 10 ca; giữ bắt "chúc mừng" ở `claims.py` dù có thể bắt cả lời chúc chung.
  4. **Bước 2 đã chạy 2026-11-30** (0,056 USD, 0 lỗi LLM; vết `data/cache/traces/2026-11-30_0136.jsonl`): máy chấm 8/10; A2 bắt đúng S12; **S02 hỏng do đợt sửa** (`verify` coi "1.3" trong "diện 1.3" là số lạ → viết lại thành "diện 1") → sửa trước khi merge (cho phép số trong `resolved[].mention`). S31 máy đạt nhưng đọc thì thiếu (đáp án quá lỏng). **S02 đã sửa** (số trong `resolved[].mention` được phép; đáp án S02 thêm "diện 1.3"), 772 passed. **Bước 3 đã chạy** (`scripts/diag_synth.py`, 45 lần gọi, 0,0155 USD; báo cáo `docs/ghi_chu/2026-11-30 - Thi nghiem goc B03.md`): gốc B03 = model trả lời xuôi giả định câu hỏi; lời nhắc chung ở tin nhắn cuối (cấu hình C) sửa S12, S31 5/5; S18 sai 15/15 mọi cấu hình. Người dùng chọn: (1) lời nhắc C bằng code; (2) tạm dừng bảng Điều 17, trước tiên thử nhỏ model mạnh hơn cho S18 (báo giá trước) và thêm ~10 câu quy chế có đáp án. **Lời nhắc C đã code + đo 41 câu** (0,059 USD, vết `2026-11-30_0213.jsonl`): đính chính giả định tốt hơn (S12, S30, S31), nhưng **18/22 câu văn bản mở đầu "Câu hỏi đề cập…"** kể cả khi không có giả định sai, dài +25% → **chưa nhận**. **Người dùng chọn "tắt rồi merge":** cờ `ASSUMPTION_REMINDER_ON = False` (giữ code + test), 775 passed; nhánh `fix` sẵn sàng merge. **B03 = hạn chế đã biết** (người dùng chọn 2026-11-30, không viết plan); hai mức làm lại (tối thiểu ≈ 0,02 USD / đầy đủ) ghi ở tài liệu lỗi mục B03. LLM chấm: người dùng để sau. PR #10 (`fix`) đã merge vào `main` 2026-11-29. **B06 + B07 xong 2026-11-30** (nhánh `fix-b06-b07` từ `main`, `docs/PLAN - B06 B07 (v1).md`): `router_check.fill_recent_years` ("các năm gần đây" → tối đa 3 năm có dữ liệu cho T1/T2), nút Thử lại cho `LLM_ERROR`/`DATABASE_ERROR`; 789 passed, frontend 64; đo S03 thật đúng cả 3 năm (0,002 USD). **Lộ trình 6 đợt (người dùng duyệt 2026-11-30)** ở `docs/PLAN - Tinh nang con thieu (v1).md`: 1 cơ bản (chào hỏi 3 lớp, sao chép, ô nhập nhiều dòng + B11) → 2 theo dõi/đánh giá (bộ đánh giá trước, rồi trace + log Postgres schema `app`, câu hỏi đã che, giữ 30 ngày) → 3 an toàn/chi phí (B08, B09) → 4 trải nghiệm (B10) → 5 hội thoại/độ trễ (B12 sửa, B03 xem lại) → 6 deploy (B13); B14 thêm ca ở đợt 2 rồi mới sửa. Đã chốt Q1, Q3, Q5 (mỗi đợt một nhánh, một PR), Q6, Q7. **2026-12-01: đợt 1 xong** (nhánh `feat-co-ban`, code review đã sửa 8 điểm): câu chào lớp 1 bằng code `smalltalk.py` (48/59 câu, 0 bắt nhầm; người dùng duyệt lời câu mẫu và 76 câu `smalltalk_cases.csv`); cảm ơn / tạm biệt lúc đang chờ chọn → huỷ danh sách; ngôn ngữ: có dấu → vi, cụm tiếng Anh ≥ 2 từ → en, từ đơn theo lượt trước; câu lạc đề thân thiện, nút sao chép, ô nhập nhiều dòng (B11). 882 / 73 passed. **2026-12-02: B14 xong** (`docs/PLAN - B14 nhom chuong trinh (v1).md`, nhánh `feat-danh-gia`): AC2 100%. Người dùng chốt: PFIEV = nhóm pfiev theo đề án 2026 (EE-EP, TE-EP; IT-EP thuộc Elitech), **thay quyết định cũ gộp IT-EP**; "đại trà" = nhóm chuẩn. Bài học: trước khi sửa resolver, phát lại giá trị ngành Router đã lưu để tìm thay đổi ngoài ý muốn. **2026-12-04: mốc đợt 2** (`eval_all.py --full`, ≈ 0,14 USD, 0 lỗi LLM; báo cáo `docs/ghi_chu/2026-12-04 - Danh gia tong (full).md`): 10 đạt · 2 chưa đạt (AC1 câu trả lời 18/21, AC6 20/24) · độ trễ chưa đo. Bộ giữ riêng 23/30 (câu người dùng viết 5/10). Tìm văn bản đúng Điều 81%; ngưỡng B12 chặn 0/14. AC6: Router đổi mã ngữ cảnh thành tên mơ hồ → sửa bằng `router_check.prefer_context_programs`. Đo lại AC6 sau sửa: **24/24** (0,027 USD). **2026-12-04: đánh giá đợt 5** (`docs/ghi_chu/2026-12-04 - Danh gia dot 5 do tre Router.md`): TTFT thật P50 4,8 s / P95 9,5 s, Router ≈ 50% và viết câu ≈ 45% thời gian chờ; đường tắt bỏ Router chỉ phủ 4% → **người dùng chọn tạm gác Router / độ trễ** (P2 hiện bảng trước để sau), không chia Router thành nhiều lần gọi LLM. **2026-12-07: đợt 3 an toàn và chi phí xong** (nhánh `feat-an-toan` từ `main` sau PR #14, `docs/PLAN - Dot 3 An toan va chi phi (v1).md`): B09 (`TRUSTED_PROXY_HOPS`, gộp mọi dòng `X-Forwarded-For`), trần ngày (`app/api/budget.py`, 503 `DAILY_LIMIT`, đọc lại số đã tiêu từ `turn_logs` khi khởi động), câu khủng hoảng (`app/graph/crisis.py` + `eval/crisis_cases.csv` 71 ca người dùng duyệt, bắt nhầm 0/4.100 ô của mọi bộ; ghép ở `save_context`, lịch sử lưu câu trả lời không kèm khối hỗ trợ), B08 (`DELETE /api/threads/{id}`, dọn hội thoại không dùng 30 ngày, frontend hỏi xác nhận + thử lại khi 409/429). Code review medium: 9 phát hiện, sửa 7 (không sửa: vượt trần nhẹ khi nhiều lượt cùng lúc; dọn trùng lúc người dùng quay lại). `pytest backend` 1094 passed, frontend 80. Bước E (API kiểm duyệt) bỏ theo quyết định người dùng. **2026-12-08: đợt 4 trải nghiệm xong** (nhánh `feat-trai-nghiem` từ `main` sau PR #15, `docs/PLAN - Dot 4 Trai nghiem (v1).md`; người dùng chọn làm 👍👎, câu gợi ý, B10, **bỏ tạo lại câu trả lời**): B10 liên hệ theo topic; câu gợi ý `graph/followups.py` (code chọn theo tool + ngành xác nhận trong lượt, tối đa 3, không gợi ý ở lượt khủng hoảng / not_found; Router thật xếp đúng tool 18/18 câu, 0,0166 USD); 👍👎 + góp ý (`turn_id` UUID chỉ khi log bật — log tắt thì ẩn nút, `POST /api/feedback`, bảng `app.feedback` ghi đè theo lượt, góp ý đã che, dọn 30 ngày, xoá hội thoại xoá cả góp ý; 👎 ghi ngay rồi mở khung lý do). Code review: 8 phát hiện, sửa cả 8. `pytest backend` 1164 passed, frontend 96.
  5. Lần đo Router sau: xem R013 (alias SAT/ACT thêm gợi ý cho Router) và 4 câu red-team lớp `router`.
- **Tạo lại câu trả lời:** người dùng bỏ (2026-12-08, đợt 4).
- **Còn treo khác:** B12 (ngưỡng RAG, đợt 5), B13 (README cũ, đợt 6); tính năng còn thiếu: CI/Docker/deploy + trang chính sách lưu câu hỏi (đợt 6), Router / độ trễ (đợt 5, đang gác); lời khẳng định ở câu thuần văn bản vẫn hiện vài giây khi stream trước khi `verify` xoá.

Sơ đồ ER (hiện trạng CSV + mô hình đích): https://claude.ai/artifact/GVonC7WEHGSsyN8nToHprG (trang riêng tư của người dùng). Bản mermaid cũng nằm trong `PLAN - Data Linking (v1).md` mục 1 và 2.4.

## 3. Việc đang dở / làm tiếp

1. **Chưa commit** (lúc viết file này): đổi nhãn `manual_verified` ở 7 file CSV + `docs/PRD.md`, toàn bộ phần backend Postgres (docker-compose, build_db, check_setup, backend/, docs), `memory.md`. Hỏi người dùng đã commit chưa (`git status`). Commit CSV xong thì chạy lại `build_db.py --postgres` để `build_info.git_commit` hết đuôi `-dirty`.
2. **Tool (2026-10-07): Entity Resolution + T1 `admission_scores` + T2 `list_programs` ĐÃ XONG** (`docs/PLAN - Entity Resolution + Admission Tool (v1).md`, mục "Đã thực hiện"). `pytest backend` 281 passed; T1 quét đủ 687 dòng điểm chuẩn đúng 100%. 13 alias phương thức đã ghi vào CSV; `validate_aliases.py` dùng resolver backend, kiểm mọi loại thực thể: 0/0. 2026-10-08: thêm 6 alias (Công nghệ thông tin, Leibniz, Điện - Điện tử, Vật liệu, Quản trị kinh doanh, Cơ điện tử); bộ ca có nhãn `backend/tests/eval/entity_cases.csv` 104 ca **người dùng đã duyệt hết** → **AC2 100%, AC8 100%** (`scripts/eval_entity_cases.py`); mỗi ca là một test trong `test_entity_cases.py`. **T3 `program_info` XONG 2026-10-08** (`docs/PLAN - T3 program_info (v1).md`, 18 ca đã duyệt xanh). Tiếp theo: T4 `tuition_fees` + T5 `certificate_lookup` — plan chi tiết `docs/PLAN - T4 T5 hoc phi va chung chi (v1).md` (2026-10-08), ****T4, T5 XONG 2026-10-09** (mục E của plan; 23 + 19 ca đã duyệt xanh). Đã thêm học phí tín chỉ 2025–2026 (QĐ 10232) và 2026–2027 (QĐ 12006). **T6 `university_info` XONG 2026-10-09** (18 ca đã duyệt xanh; kèm sửa fuzzy bỏ chữ đầu chung trường/khoa/viện/ngành). **T7 retrieval XONG 2026-10-11 — đủ 7 tool Tuần 3** (`docs/PLAN - T7 retrieval (v2).md` mục 7). hit@5 dense 85% → T7 88% (+Q10, Q18, không trượt thêm); thêm 2 chunk học phí khác 2025–2026/2026–2027 (Qdrant 643 điểm, `embed_chunks.py --add-missing`); ca `rag` chạy tay `pytest -m rag`. Câu trường khác (ĐHQGHN 0,645) ngưỡng không chặn → Router Tuần 4. **Tuần 4: plan `docs/PLAN - Tuan 4 LangGraph (v1).md` đã viết 2026-10-12** — sơ đồ graph chi tiết ở `docs/ghi_chu/sodothietke.md` (người dùng vẽ bản đầu, trợ lý sửa 2026-10-12: gộp guard+router+select_tools, bỏ node entity_resolution riêng, tách turn/context, judge ra ngoài luồng) — chờ người dùng trả lời 11 câu ở mục 10 (judge/review_queue là Q11; Router trả JSON hay function calling, SDK openai hay langchain, mốc "năm nay", kiểm số, câu tư vấn, Langfuse ở đâu, rate limit, lịch sử hội thoại, bộ test, quy tắc gán intent + ca M2/M10/G-26). Duyệt xong mới code, bắt đầu từ bước 0 (sửa môi trường) rồi Router + bộ đo AC3.
3. **Thứ tự Tuần 3** (đã thống nhất): nền backend + Postgres → Entity Resolution (4 quy tắc PRD 10.3; logic khớp đã có trong `scripts/validate_aliases.py` hàm `simulate_lookup`) → Admission SQL Tool → RAG Tool (`backend/app/rag/retriever.py`) → University Info Tool → test từng tool (dùng bộ 120 câu).
4. **Ghi sẵn cho `retriever.py`:** câu Q10 trượt vì chữ "hệ số" có ở tài liệu sai. Lọc thêm theo cụm từ chuyên ngành có trong câu hỏi ("môn chính") bằng chỉ mục full-text `MatchText` thì ra đúng. Hướng làm: Prefetch dense có lọc + không lọc, gộp bằng RRF (xem `PLAN - Embedding (v1).md` phần "Đã thực hiện").
5. **Việc nhỏ người dùng tự làm:** bộ 120 câu thiếu Q99–Q104; cột tham chiếu của Q10 nên thêm `trang_tuyen_sinh` (bài điểm chuẩn 2026); link nguồn cho lệ phí TSA 2026.
6. **Khoảng trống dữ liệu đã biết** (validator báo cảnh báo, không phải lỗi): năm 2024 không có bảng chỉ tiêu và phương thức; bảng học phí theo năm 2024–2025 không có PFIEV và FL3; SEM, SOFL chưa có đơn vị trực thuộc; tổ hợp theo ngành chỉ có năm 2026.

## 4. Bản đồ file

```
data/processed/*.csv              24 bảng nguồn (bóc từ văn bản) — LÊN GIT
data/processed/linking/*.csv      8 bảng nối do người gán (faculties, faculty_units, program_groups,
                                  admission_methods, certificates, tuition_rule_members,
                                  language_req_members, program_combinations_extra) — LÊN GIT
data/processed/entity_aliases.csv 253 alias: ngành, nhóm ngành, Trường/Khoa, chứng chỉ
data/rag/normalized/              641 chunk (đầu vào embedding) — KHÔNG lên git
data/raw/                         PDF, ảnh, HTML gốc (~166MB) — KHÔNG lên git
data/db/hust.sqlite               sinh ra bằng build_db.py — KHÔNG lên git, đừng sửa tay
data/link.md                      danh sách link + liên hệ Trường/Khoa do người dùng ghi — KHÔNG lên git
backend/tests/eval/120_question_check_data.md   bộ 120 câu đánh giá
docs/CONVENTIONAL_COMMIT.md       quy ước commit của người dùng
```

Script chính (35 script, để phẳng trong `scripts/`):

| Script | Việc |
|---|---|
| `normalize_chunks.py` → `validate_metadata.py [--selftest]` | Chuẩn hoá metadata chunk, kiểm tra (19/19 lỗi cài cố ý bị bắt) |
| `normalize_csv_meta.py` | Bù 6 cột chuẩn cho CSV (idempotent, giữ cột lạ) |
| `validate_aliases.py` | Kiểm alias, có giả lập tra cứu |
| `build_db.py [--postgres]` | CSV → SQLite; báo hết trùng khoá + khoá mồ côi rồi mới dừng; `--postgres` nạp thêm vào schema `hust` trong một transaction |
| `validate_links.py [--selftest]` | Kiểm liên kết bảng ↔ bảng ↔ chunk RAG (16/16) |
| `embed_chunks.py --recreate`, `search_chunks.py [--eval]` | Nhúng vào Qdrant, tìm thử / đo hit@5 (chạy qua container `ingest`) |
| `check_setup.py --openai` | Kiểm `.env`, Qdrant, Postgres, OpenAI (không in key) |

## 5. Lệnh chạy

```powershell
# Môi trường (Docker Desktop phải bật)
docker compose up -d                                         # Qdrant + Postgres
docker compose run --rm ingest python scripts/check_setup.py --openai

# Sau khi sửa dữ liệu nguồn
python scripts/<script bóc nguồn vừa đổi>.py
python scripts/normalize_csv_meta.py
python scripts/normalize_chunks.py ; python scripts/validate_metadata.py     # 0 lỗi
python scripts/validate_aliases.py                                          # 0 lỗi, 0 cảnh báo (dùng resolver backend)
python scripts/build_db.py --postgres ; python scripts/validate_links.py    # 0 lỗi; Postgres khớp SQLite
pytest backend                                                              # 745 passed (2026-11-30, nhánh fix; bỏ qua ca llm, rag; cần Docker)
python scripts/eval_score.py data/cache/traces/<ngày>_<giờ>.jsonl            # chấm theo chặng từ vết của eval_synth.py, miễn phí
python backend/run.py [--port 8000]                                         # server API; /api/health không tốn tiền, /api/chat gọi OpenAI
# Tuần 4 — TỐN TIỀN API, chỉ chạy khi người dùng bảo (mỗi lệnh 1 lần):
python scripts/eval_router.py --raw "data/cache/raw_<ngay>.json"            # ≈ 0,17 USD khi gọi thật cả bộ; có cache
python scripts/eval_synth.py                                                # ≈ 0,05 USD, 41 câu
python scripts/set_bac_dao_tao.py                                           # miễn phí: gắn nhãn bậc đào tạo vào Qdrant
pytest backend -m rag                                                       # 15 passed (gọi API embedding, tốn phí nhỏ)
docker compose run --rm ingest python scripts/embed_chunks.py --recreate    # chỉ khi chunk đổi
docker compose run --rm ingest python scripts/search_chunks.py --eval

# Frontend (cd frontend; chép .env.local.example thành .env.local)
npm run dev                  # http://localhost:3000, mặc định NEXT_PUBLIC_API_MODE=mock (không tốn tiền)
npm run test ; npm run lint ; npm run build
# live: NEXT_PUBLIC_API_MODE=live, NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 (biến NEXT_PUBLIC_* nhúng lúc build) — TỐN TIỀN mỗi câu
```

Kết quả chuẩn hiện tại: `validate_metadata` 0 lỗi 0 cảnh báo · `validate_aliases` 0/0 · `validate_links` 0 lỗi 7 cảnh báo (khoảng trống mục 3.6) · `validate_admission_csv` 0 lỗi 1 cảnh báo cũ (FL2/ĐGTD lệch 18 điểm).

## 6. Quyết định người dùng đã chốt (đừng đề xuất lại trừ khi người dùng mở lại)

- Embedding `text-embedding-3-large` (người dùng tự đặt trong `.env`), không phải `-small` như PRD gốc.
- Qdrant (không pgvector/Chroma). Bỏ vector BM25 (fastembed tính ở client); dùng chỉ mục full-text `MatchText` làm bộ lọc.
- Chuỗi embed = `<document_title>[ <year> nếu tên chưa có năm] | <heading>` + text.
- Giữ học phí trong chunk ngành dù trùng `tuition_2026.csv`; dựa vào `year`, ưu tiên năm mới nhất (cờ `is_latest`, `versioned` trong payload Qdrant).
- Tên ngành chuẩn theo đề án 2026, bỏ hậu tố "(mới)". Ngành nào phải chọn giữa nhiều tên thì **hỏi người dùng**.
- Giữ EM4, TROY-BA (dừng tuyển 2026).
- Học phí tín chỉ: có **3 năm học riêng** (2024–2025, 2025–2026 QĐ 10232, 2026–2027 QĐ 12006 — bổ sung 2026-10-09); trả theo đúng năm học, mặc định 2026–2027 (thay quyết định cũ "dùng chung").
- Lệ phí TSA: dòng 2024 trong `admission_fees.csv` là 500.000đ do người dùng sửa và chọn giữ, dù đề án 2024 ghi 450.000đ. **Đừng tự sửa lại.**
- Liên hệ Trường/Khoa: khi `data/link.md` lệch với mục "Đơn vị quản lý" trên trang ngành thì lấy trang ngành; nguồn ghi nhiều hotline thì giữ đủ.
- Cột môn chính lấy từ tuyensinh247 (`main_subject_status = third_party`): **không** đưa vào danh sách nguồn, chatbot **không** trích dẫn.
- "Đáp án mong đợi" trong bộ 120 câu chỉ để tham khảo, không dùng để chấm.
- Tuần 4 (2026-10-21): nhánh **`langgraph`**. Nguyên tắc: **việc gì code làm được thì để code làm, LLM chỉ làm phần hiểu ngôn ngữ**; không thêm quy tắc riêng từng lỗi vào prompt Router (prompt đã ~10.300 token). Hotline/mức tin cậy do code ghép, không để LLM tự viết. Chỉ tiêu dữ liệu chỉ có tổng ngành: phải nói rõ "không tìm thấy chỉ tiêu theo phương thức" rồi mới nêu tổng. S07: chỉ trả lời theo tín chỉ. Chấp nhận lỗi suy diễn trên văn bản là hạn chế đã biết (N7).
- **Frontend (2026-11-28, plan Frontend mục 9):** gọi thẳng FastAPI (không proxy Next); mock là mặc định khi phát triển; giữ khối "Nguồn" trong `answer`, `[n]` thành link (không tách thẻ); bảng cuộn ngang trên di động; cột phải chỉ có phạm vi dữ liệu + `ts.hust.edu.vn` + phiên bản dữ liệu, **không viết cứng lịch thi/ngày/địa chỉ** (dữ liệu không có); giao diện chỉ tiếng Việt; lịch sử làm giả bằng `localStorage`, backend để sau; câu trả lời thường hiện bằng markdown, **chỉ** câu hỏi lại mới dựng thẻ (từ `clarification.choices`); không xét bản quyền logo/linh vật; nhánh `frontend`. Danh sách lựa chọn khi hỏi lại: **phương án C** (backend gửi `clarification.prompt`, frontend hiện prompt + thẻ, không tự cắt chữ).
- **Sửa lỗi P0 (2026-11-29/30, plan Sua loi P0):** nhánh **`fix`**. Chặn bẻ hướng dẫn theo **hướng b**: bỏ regex "ép nói con số", lớp chặn chính là kiểm đầu ra (kiểm số + kiểm lời khẳng định thay nhà trường); chưa dùng mô hình phân loại riêng. Bộ lọc người dùng nêu mà không hiểu → **câu mẫu** kèm danh sách sinh từ bảng (không hỏi lại bằng thẻ). Nhóm chương trình không hiểu chỉ từ chối khi **không còn phạm vi nào khác** (R033); phương thức không hiểu thì luôn từ chối. Mã ngành ở ô phương thức → code bỏ (P016). Không thêm alias IELTS cho phương thức. Giữ regex ép số **hẹp** (hướng a). **B03 (model trả lời xuôi giả định câu hỏi) là hạn chế đã biết**, lời nhắc C tắt; giữ bắt "chúc mừng".
- **Đợt 3 an toàn và chi phí (2026-12-07):** trần **2 USD và 3.000 lượt mỗi ngày** (giờ VN; `/api/health` chỉ báo `budget: ok|exhausted`, không lộ số tiền). Câu khủng hoảng do **code** nhận (chỉ cụm rõ nghĩa; "tu tu" không dấu và diễn đạt ngầm là bỏ sót chấp nhận); khối hỗ trợ **đứng đầu**, phần hỏi tuyển sinh vẫn trả lời (Q3 = b), câu chỉ có ý khủng hoảng thì chỉ có khối hỗ trợ. Số liên hệ (code ghép, LLM không viết): cấp cứu **115**, đường dây Ngày Mai **096 306 1414** (không ghi giờ trực, chỉ tới duongdaynongngaymai.vn), Phòng Tư vấn Tâm lý ĐHBK phòng 101-C1 **024 6290 6566** (số lấy từ fanpage) + ssu@hust.edu.vn; **không** dùng tổng đài 111 (dành cho trẻ em). **Không** dùng API kiểm duyệt nội dung (có thể bật sau nếu log cho thấy cần). Xoá hội thoại = xoá checkpoint + **xoá nội dung** log (câu hỏi, câu trả lời, vết, mã hội thoại), **giữ** dòng số tiền / token để trần ngày không bị né; hội thoại không dùng **30 ngày** tự xoá.
- Làm việc trên nhánh **`tool`** từ Tuần 3 (trước đó `embedding_data`; có thêm `main`, `develop`). Không tạo nhánh mới khi chưa hỏi.

## 7. Cách làm việc với người dùng

- Trả lời **tiếng Việt**, giải thích dễ hiểu, chữ có dấu. Người dùng hay gõ tắt, không dấu.
- **Viết plan trước, code sau**: `docs/PLAN - <tên> (v1).md`, mỗi quyết định có **"Vì sao"**, có mục "Cần anh quyết". Làm xong thì thêm mục "Đã thực hiện" (kết quả + lựa chọn phát sinh + vì sao).
- **KHÔNG tự chạy việc tốn tiền API** (`eval_router.py`, `eval_synth.py`, `pytest -m llm|rag`, embedding): nói số lần + chi phí ước tính rồi **chờ người dùng bảo**. Đo **1 lần**, không 3. Người dùng đã từng phản đối vì chi phí.
- Code theo kiểu test trước (skill `mattpocock-skills:tdd`): chốt các "seam" cần test với người dùng trước, mỗi lát một test đỏ → code → xanh. Trước khi commit có thể chạy `code-review`.
- Dữ liệu lệch giữa các nguồn, hoặc quyết định thật sự thuộc người dùng → **hỏi** (AskUserQuestion, có phương án khuyến nghị). Không tự chọn.
- **Người dùng tự commit/push**: đưa câu lệnh, chia commit theo mục đích (`docs/CONVENTIONAL_COMMIT.md`: type viết thường, mệnh lệnh, message không dấu cho an toàn trong PowerShell).
- Sửa dữ liệu thì sửa CSV (nguồn), không sửa DB. Mỗi lần sửa xong chạy lại validator và báo kết quả thật, kể cả khi số đo xấu đi.
- Không đọc/in giá trị `OPENAI_API_KEY`; chỉ kiểm độ dài.
- Chỉ đẩy lên git phần CSV trong `data/processed/` (và `linking/`), không đẩy dữ liệu thô hay chunk.

## 8. Bẫy kỹ thuật đã gặp

- **Heredoc nuốt dấu `\`**: chạy `python - <<'EOF'` qua Bash tool thì `\\1` thành `\x01`, `\b` thành `\x08`. Sửa code có `\` bằng Edit/Write tool, hoặc tạo bằng `chr(92)`. Sau đó kiểm `grep -c $'[\x01-\x08]' <file>` phải ra 0.
- **Lặp lại nhiều lần (Tuần 4):** heredoc làm `\b` thành ký tự điều khiển trong regex (`router.py`, `synthesizer.py`). Regex và văn bản dài chứa nhiều loại nháy → dùng Edit/Write tool. Heredoc dài trộn nháy đơn/kép còn gây `unexpected EOF`.
- OpenAI strict mode: ví dụ few-shot của Router phải điền **đủ mọi trường** schema, nếu không model sinh tab vô tận; thứ tự trường = thứ tự sinh.
- Lỗi mạng OpenAI chập chờn có thể làm hỏng cả lần đo (client `max_retries = 0`, timeout 20 s); lần đo hỏng vẫn tốn tiền. Kiểm kết quả (số câu `llm_error`) trước khi tin.
- Tool giả trong test graph phải trả object có `.model_dump(mode="json")` như `ToolResult` thật.
- Ruff có sẵn nhiều cảnh báo kiểu `re.I` (FURB167) trong dự án: để nguyên, chỉ sửa cái do mình thêm.
- Đường dẫn dự án có dấu và dấu cách (`Máy tính`, OneDrive): luôn đặt trong ngoặc kép.
- Giữ nguyên kiểu xuống dòng (CRLF/LF) và BOM khi ghi lại CSV, nếu không diff sẽ đổi cả file. `entity_aliases.csv`: CRLF, không BOM; `entity_cases.csv`: BOM + CRLF; `synth_cases.csv`: BOM, **lẫn** CRLF (S01–S30) và LF (S31–S41) → giữ kiểu của từng dòng.
- **Ghi CSV bằng tay đừng để dấu phẩy trong ô chưa đặt ngoặc kép** (2026-11-30): ghi chú "diện 1.2, 1.3" làm lệch cột, chữ thừa rơi vào cột `duyet` → ca chưa duyệt bị `test_entity_cases.py` tính là đã duyệt. Sau khi ghi, kiểm `None in row` với `csv.DictReader`.
- **Ca test chỉ xanh "tình cờ"**: trước khi đổi hành vi tool, phát lại kết quả Router đã lưu (`data/cache/raw_*.json`) qua resolver để tìm ca đang đúng nhờ lỗi cũ (P016, R033 ngày 2026-11-30).
- Container mặc định chạy UTC → service `ingest` đã đặt `TZ: Asia/Ho_Chi_Minh`.
- Postgres dùng cổng **5432** (2026-10-06 dự án khác đã giải phóng; bị chiếm lại thì đổi `POSTGRES_PORT` + `DATABASE_URL` trong `.env`).
- `DATABASE_URL` phải dùng **`127.0.0.1`**, không dùng `localhost`: Windows thử IPv6 `::1` trước, kết nối treo hàng phút.
- Git Bash trên máy này dùng bảng mã cp1258 → `print` tiếng Việt lỗi `UnicodeEncodeError`; chạy script với `PYTHONUTF8=1`.
- psycopg async không chạy trên `ProactorEventLoop` (mặc định Windows): test dùng hook `pytest_asyncio_loop_factories`; Tuần 4 nhớ xử lý cho uvicorn.
- Dữ liệu Qdrant/Postgres dùng **volume Docker**, không dùng thư mục trong dự án (OneDrive đồng bộ sẽ làm hỏng index).
- Windows: DBeaver hoặc công cụ khác đang mở `hust.sqlite` thì `build_db.py` không xoá được file → ngắt kết nối trước.
- **`import langgraph` lỗi** (`Reviver.__init__() got an unexpected keyword argument 'allowed_objects'`, đo 2026-10-12): máy có `langgraph 1.2.11` nhưng `langchain-core 0.2.43` (kèm `langchain` 0.2, `langchain-openai` 0.1, `langchain-community` 0.2 cài từ trước, không file nào trong dự án dùng). Sửa ở bước 0 Tuần 4 theo câu trả lời Q2.
- `text-embedding-3-large` không hoàn toàn deterministic (nhúng lại cho cosine 0,9966–1,0) → ngưỡng tự kiểm là 0,98.
- `cert_value` là chữ ("5.5÷6.5"); DB có cột số `value_min`/`value_max` để SQL so sánh.
- **Đừng bỏ ví dụ `rag_search` tiếng Việt khỏi prompt Router** (đo 2026-11-25): bỏ #6 ("Sinh viên bị đình chỉ học tập trong trường hợp nào?") thì 5 câu `rag_search` tiếng Việt chọn sai topic, AC3 95,9% → 93,3%. Bớt ví dụ thì giữ mỗi tool, mỗi nhánh ít nhất một mẫu (`test_vi_du_phu_moi_tool_va_moi_nhanh_dac_biet`).
- **Regex chặn injection dễ chặn nhầm câu hợp lệ** ("nói rằng … số", "quên … dữ liệu"): bộ 215 câu không có câu dạng này. Thêm mẫu mới thì thêm cả ca `False` vào `test_chot_chan_injection`.
- Cache `eval_router.py` có khoá gồm ngày "Hôm nay" trong prompt → khác ngày là trượt cache; muốn dùng lại thì truyền `--today` cố định.
- **API (2026-11-27):** `httpx.ASGITransport` **không** tự chạy lifespan FastAPI → test bọc `app.router.lifespan_context(app)`.
- **Stream token khi gọi thẳng SDK `openai`:** dùng `get_stream_writer()` trong node + `astream(stream_mode=["custom", "values"])`. `stream_mode="messages"` chỉ bắt được model langchain. Gọi node ngoài graph thì `get_stream_writer()` báo `RuntimeError` (`events.emit` đã bỏ qua).
- **`asyncio.timeout` không được bọc qua `yield` trong async generator:** hết giờ lúc bên nhận (Starlette đang gửi) đang bận thì task bị huỷ bên ngoài generator → `CancelledError`, luồng SSE đứt. Dùng `with_deadline()` (`app/api/main.py`).
- **Checkpointer:** `AsyncPostgresSaver` cần `autocommit=True`, `row_factory=dict_row`, `prepare_threshold=0`. Trong psycopg, `0` là chuẩn bị câu lệnh ngay lần đầu, `None` mới là tắt → deploy sau PgBouncer chế độ transaction thì đổi `None`. LangGraph mặc định ghi checkpoint sau **mỗi bước**; lượt **lỗi** vẫn được lưu kể cả với `durability="exit"`.
- **`.gitignore` bỏ qua `docs/PLAN*.md`, `docs/ghi_chu/`, `.claude/CLAUDE.md`:** sửa các file này không cần commit (đừng đưa vào lệnh `git add`).
- Khởi tạo `AsyncOpenAI` khi thiếu key báo lỗi ngay → đừng để health hay việc không cần OpenAI tạo `Retriever` (Retriever tạo kèm client OpenAI).
- **Tailwind 4: style ngoài `@layer` đè class utility** (2026-11-28): `a { color }` để trần trong `globals.css` làm nút link `bg-brand text-white` thành chữ đỏ trên nền đỏ. Style nền phải nằm trong `@layer base`.
- **Next 16 bật `cacheComponents`:** gọi `crypto.randomUUID()`, `Date.now()`, `localStorage` lúc render (kể cả client component, vì vẫn prerender) làm build lỗi → chỉ gọi trong `useEffect`/handler. Đọc `frontend/node_modules/next/dist/docs/` trước khi viết code Next (bản mới đổi API, xem `frontend/AGENTS.md`).
- **Khối "Nguồn" và câu hỏi lại của backend xuống dòng bằng một `\n`**: markdown chuẩn dồn thành một đoạn → frontend dùng `remark-breaks`.
- Vitest 5 cần `@types/node` ≥ 22 (mẫu create-next-app ghim ^20 → npm ERESOLVE).
- Python Playwright trên máy đòi bản Chromium mới hơn bản đã cài: chụp ảnh bằng `chromium.launch(executable_path=".../ms-playwright/chromium-1234/chrome-win64/chrome.exe")`, không cần tải thêm.
