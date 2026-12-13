// Gọi /api/chat/stream (PLAN - Frontend 3.1, 3.3; seam S3).
// Mọi lỗi (HTTP khác 200, mất mạng) đổi thành sự kiện `error` + `done`: giao diện chỉ xử lý một loại luồng.
import { parseSSE } from "./sse";
import type { ChatRequest, ErrorData, FeedbackRequest, StreamEvent } from "./types";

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

/** B08: xoá hội thoại ở máy chủ (checkpoint + nội dung log). true = đã xoá; lỗi hay mất mạng → false, không ném
 *  (giao diện đã xoá ở máy, chỉ báo "chưa xoá được trên máy chủ"; máy chủ tự dọn sau 30 ngày).
 *  409 (vừa bấm Dừng / vừa trả lời xong, máy chủ chưa nhả khoá hội thoại) và 429: chờ rồi thử lại, tối đa 3 lần
 *  (review đợt 3) — người dùng không còn bản ở máy để tự thử lại. */
const DELETE_TRIES = 3;
const MAX_WAIT_MS = 10_000;
const realSleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/** 👍👎 + góp ý (PLAN Đợt 4 bước C). Lỗi gì cũng trả false: góp ý là việc phụ, không làm hỏng trang. */
export async function sendFeedback(
  body: FeedbackRequest,
  opts: { baseUrl: string; fetch?: typeof fetch },
): Promise<boolean> {
  try {
    const res = await (opts.fetch ?? fetch)(`${opts.baseUrl}/api/feedback`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    return res.ok;
  } catch {
    return false;
  }
}

export async function deleteThread(
  id: string,
  opts: { baseUrl: string; fetch?: typeof fetch; sleep?: (ms: number) => Promise<void> },
): Promise<boolean> {
  const doFetch = opts.fetch ?? fetch;
  const sleep = opts.sleep ?? realSleep;
  for (let attempt = 1; attempt <= DELETE_TRIES; attempt++) {
    let res: Response;
    try {
      res = await doFetch(`${opts.baseUrl}/api/threads/${id}`, { method: "DELETE" });
    } catch {
      return false;
    }
    if (res.ok) return true;
    if ((res.status !== 409 && res.status !== 429) || attempt === DELETE_TRIES) return false;
    const after = Number(res.headers.get("Retry-After"));
    await sleep(Math.min(after > 0 ? after * 1000 : attempt * 1000, MAX_WAIT_MS));
  }
  return false;
}
