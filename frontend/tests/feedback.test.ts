// 👍👎 + góp ý (PLAN - Dot 4 Trai nghiem buoc C): gửi lên máy chủ, mock nhận được.
import { describe, expect, test, vi } from "vitest";
import { sendFeedback, streamChat } from "@/lib/api";
import { createMockFetch } from "@/lib/mockApi";
import type { ChatResponse, StreamEvent } from "@/lib/types";

const BODY = {
  thread_id: "00000000-0000-4000-8000-000000000001",
  turn_id: "00000000-0000-4000-8000-000000000002",
  rating: "down" as const,
  reason: "sai_thong_tin" as const,
  comment: "Điểm sai",
};

describe("sendFeedback", () => {
  test("POST /api/feedback đúng body; 204 → true", async () => {
    const f = vi.fn(async () => new Response(null, { status: 204 }));
    expect(await sendFeedback(BODY, { baseUrl: "http://api.test", fetch: f as unknown as typeof fetch })).toBe(true);
    expect(f).toHaveBeenCalledWith("http://api.test/api/feedback", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(BODY),
    });
  });

  test("máy chủ từ chối hoặc mất mạng → false (không ném lỗi)", async () => {
    const off = (async () => new Response("{}", { status: 503 })) as unknown as typeof fetch;
    const down = (async () => { throw new TypeError("Failed to fetch"); }) as unknown as typeof fetch;
    expect(await sendFeedback(BODY, { baseUrl: "", fetch: off })).toBe(false);
    expect(await sendFeedback(BODY, { baseUrl: "", fetch: down })).toBe(false);
  });
});

describe("mock API", () => {
  test("nhận góp ý (204) và câu trả lời có mã lượt để hiện nút 👍👎", async () => {
    const mock = createMockFetch({ delayMs: 0 });
    expect(await sendFeedback(BODY, { baseUrl: "", fetch: mock })).toBe(true);
    const evs: StreamEvent[] = [];
    const req = { thread_id: BODY.thread_id, message: "Điểm chuẩn ngành Khoa học Máy tính 2025?", choice: null };
    for await (const e of streamChat(req, { baseUrl: "", fetch: mock })) evs.push(e);
    const final = evs.find((e) => e.event === "final")!.data as ChatResponse;
    expect(final.turn_id).toMatch(/^[0-9a-f-]{36}$/);
  });
});
