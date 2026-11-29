import { describe, expect, test, vi } from "vitest";
import { streamChat } from "@/lib/api";
import type { StreamEvent } from "@/lib/types";

const REQ = { thread_id: "00000000-0000-4000-8000-000000000001", message: "TE1 – Kỹ thuật Ô tô", choice: "TE1" };

function sseResponse(body: string): Response {
  return new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } });
}

async function run(fetchImpl: typeof fetch) {
  const out: StreamEvent[] = [];
  for await (const e of streamChat(REQ, { baseUrl: "http://api.test", fetch: fetchImpl })) out.push(e);
  return out;
}

describe("streamChat", () => {
  test("200: gửi đúng request, chuyển nguyên các sự kiện SSE", async () => {
    const fetchImpl = vi.fn(async () =>
      sseResponse('event: meta\ndata: {"thread_id": "x"}\n\nevent: status\ndata: {"step": "searching"}\n\nevent: done\ndata: {}\n\n'),
    );
    const evs = await run(fetchImpl as unknown as typeof fetch);

    expect(evs.map((e) => e.event)).toEqual(["meta", "status", "done"]);
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://api.test/api/chat/stream");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body as string)).toEqual(REQ);
  });

  const json = (status: number, body: object, headers: Record<string, string> = {}) =>
    (async () => new Response(JSON.stringify(body), { status, headers })) as unknown as typeof fetch;

  test("409: error THREAD_BUSY rồi done", async () => {
    const evs = await run(json(409, { error_code: "THREAD_BUSY", message: "Câu trước trong cuộc trò chuyện này chưa trả lời xong." }));
    expect(evs).toEqual([
      { event: "error", data: { error_code: "THREAD_BUSY", message: "Câu trước trong cuộc trò chuyện này chưa trả lời xong." } },
      { event: "done", data: {} },
    ]);
  });

  test("429: kèm số giây chờ từ header Retry-After", async () => {
    const evs = await run(json(429, { error_code: "RATE_LIMITED", message: "Bạn gửi quá 20 câu mỗi phút, thử lại sau 12 giây." }, { "Retry-After": "12" }));
    expect(evs[0]).toEqual({
      event: "error",
      data: { error_code: "RATE_LIMITED", message: "Bạn gửi quá 20 câu mỗi phút, thử lại sau 12 giây.", retry_after: 12 },
    });
  });

  test("500: giữ câu xin lỗi song ngữ backend gửi", async () => {
    const evs = await run(json(500, { error_code: "INTERNAL_ERROR", message: "Lỗi hệ thống", answer: "Xin lỗi... / Sorry..." }));
    expect(evs[0]).toEqual({
      event: "error", data: { error_code: "INTERNAL_ERROR", message: "Lỗi hệ thống", answer: "Xin lỗi... / Sorry..." },
    });
  });

  test("lỗi không có body JSON (proxy trả HTML): vẫn ra error có câu dễ hiểu", async () => {
    const f = (async () => new Response("<html>Bad Gateway</html>", { status: 502 })) as unknown as typeof fetch;
    const evs = await run(f);
    expect(evs[0]).toMatchObject({ event: "error", data: { error_code: "INTERNAL_ERROR" } });
    expect((evs[0].data as { message: string }).message).toMatch(/máy chủ/);
    expect(evs.at(-1)).toEqual({ event: "done", data: {} });
  });

  test("không gọi được máy chủ: error NETWORK_ERROR rồi done", async () => {
    const f = (async () => { throw new TypeError("Failed to fetch"); }) as unknown as typeof fetch;
    const evs = await run(f);
    expect(evs.map((e) => e.event)).toEqual(["error", "done"]);
    expect(evs[0].data).toMatchObject({ error_code: "NETWORK_ERROR" });
  });

  test("luồng đứt trước final (không có done): thêm error NETWORK_ERROR và done", async () => {
    const evs = await run((async () => sseResponse('event: token\ndata: {"text": "Sinh"}\n\n')) as unknown as typeof fetch);
    expect(evs.map((e) => e.event)).toEqual(["token", "error", "done"]);
    expect(evs[1].data).toMatchObject({ error_code: "NETWORK_ERROR" });
  });

  test("luồng đứt sau final: chỉ thêm done, không báo lỗi", async () => {
    const body = `event: final\ndata: ${JSON.stringify({ answer: "x" })}\n\n`;
    const evs = await run((async () => sseResponse(body)) as unknown as typeof fetch);
    expect(evs.map((e) => e.event)).toEqual(["final", "done"]);
  });

  test("người dùng bấm Dừng (AbortError): kết thúc lặng lẽ, không báo lỗi", async () => {
    const f = (async () => { throw new DOMException("aborted", "AbortError"); }) as unknown as typeof fetch;
    expect(await run(f)).toEqual([]);
  });
});
