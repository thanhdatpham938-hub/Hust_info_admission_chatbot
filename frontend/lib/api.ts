// Gọi /api/chat/stream (PLAN - Frontend 3.1, 3.3; seam S3).
// Mọi lỗi (HTTP khác 200, mất mạng) đổi thành sự kiện `error` + `done`: giao diện chỉ xử lý một loại luồng.
import { parseSSE } from "./sse";
import type { ChatRequest, ErrorData, StreamEvent } from "./types";

export interface StreamOptions {
  baseUrl: string;
  fetch?: typeof fetch;
  signal?: AbortSignal;
}

const SERVER_DOWN = "Không kết nối được máy chủ, bạn thử lại sau nhé.";
const DONE: StreamEvent = { event: "done", data: {} };

/** Body lỗi của FastAPI (ErrorBody) → ErrorData. Body không phải JSON (proxy trả HTML) → câu chung. */
async function errorOf(res: Response): Promise<ErrorData> {
  let body: Partial<ErrorData> = {};
  try {
    body = await res.json();
  } catch {
    // giữ body rỗng
  }
  const data: ErrorData = {
    error_code: body.error_code ?? "INTERNAL_ERROR",
    message: body.error_code ? (body.message ?? SERVER_DOWN) : SERVER_DOWN,
  };
  if (body.answer) data.answer = body.answer;
  const wait = Number(res.headers.get("Retry-After"));
  if (res.status === 429 && wait > 0) data.retry_after = wait;
  return data;
}

const isAbort = (e: unknown) => e instanceof DOMException && e.name === "AbortError";
const NETWORK: StreamEvent = { event: "error", data: { error_code: "NETWORK_ERROR", message: SERVER_DOWN } };

export async function* streamChat(req: ChatRequest, opts: StreamOptions): AsyncGenerator<StreamEvent> {
  const doFetch = opts.fetch ?? fetch;
  let res: Response;
  try {
    res = await doFetch(`${opts.baseUrl}/api/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
      signal: opts.signal,
    });
  } catch (e) {
    if (isAbort(e)) return; // người dùng bấm Dừng: reducer đã xử lý bằng action abort
    yield NETWORK;
    yield DONE;
    return;
  }
  if (!res.ok || !res.body) {
    yield { event: "error", data: await errorOf(res) };
    yield DONE;
    return;
  }

  // Luồng có thể đứt (mất mạng, server tắt) trước khi có done: tự đóng lượt để ô nhập không bị khoá mãi
  let answered = false;
  try {
    for await (const ev of parseSSE(res.body)) {
      yield ev;
      if (ev.event === "done") return;
      if (ev.event === "final" || ev.event === "error") answered = true;
    }
  } catch (e) {
    if (isAbort(e)) return;
  }
  if (!answered) yield NETWORK;
  yield DONE;
}

/** B08: xoá hội thoại ở máy chủ (checkpoint + log). true = đã xoá; lỗi hay mất mạng → false, không ném lỗi
 *  (giao diện đã xoá ở máy, chỉ báo "chưa xoá được trên máy chủ"; máy chủ tự dọn sau 30 ngày). */
export async function deleteThread(id: string, opts: { baseUrl: string; fetch?: typeof fetch }): Promise<boolean> {
  const doFetch = opts.fetch ?? fetch;
  try {
    const res = await doFetch(`${opts.baseUrl}/api/threads/${id}`, { method: "DELETE" });
    return res.ok;
  } catch {
    return false;
  }
}
