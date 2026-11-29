# Frontend — Hút con

Giao diện chat cho HUST Info & Admission Assistant. Thiết kế và quyết định: `docs/PLAN - Frontend (v1).md`.

```bash
cp .env.local.example .env.local   # sửa nếu cần
npm install
npm run dev      # http://localhost:3000
npm run test     # Vitest
npm run lint
npm run build
```

## Hai chế độ

| `NEXT_PUBLIC_API_MODE` | Làm gì |
|---|---|
| `mock` (mặc định) | Phát lại kịch bản ghi sẵn (`lib/mockApi.ts`). Không gọi backend, không tốn tiền OpenAI. Gõ `/429`, `/loi`, `/mang` để xem giao diện lỗi |
| `live` | Gọi `POST {NEXT_PUBLIC_API_URL}/api/chat/stream`. **Mỗi câu tốn tiền OpenAI** |

Chế độ `live` cần backend chạy (`python backend/run.py`) và `CORS_ORIGINS` trong `.env` của backend có origin của trang (mặc định `http://localhost:3000`). Mở trang bằng `127.0.0.1:3000` thì phải thêm origin đó.

## Bố cục

- `lib/`: logic thuần, có test: `sse.ts`, `chat.ts`, `api.ts`, `mockApi.ts`, `history.ts`, `types.ts`.
- `components/`: `ChatApp.tsx` ghép trang; `Chat/`, `Citation/`, `ClarificationPrompt/`, `Layout/`.
- `tests/`: Vitest + Testing Library.
- Lịch sử hội thoại lưu ở `localStorage` (chưa có endpoint backend).
