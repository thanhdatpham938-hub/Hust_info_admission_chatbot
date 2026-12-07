// B08 (PLAN - Dot 3 buoc D): xoá hội thoại ở máy chủ.
import { describe, expect, test, vi } from "vitest";
import { deleteThread } from "@/lib/api";

const ID = "00000000-0000-4000-8000-000000000001";

describe("deleteThread", () => {
  test("gửi DELETE /api/threads/{id}; 204 → true", async () => {
    const f = vi.fn(async () => new Response(null, { status: 204 }));
    expect(await deleteThread(ID, { baseUrl: "http://api.test", fetch: f as unknown as typeof fetch })).toBe(true);
    expect(f).toHaveBeenCalledWith(`http://api.test/api/threads/${ID}`, { method: "DELETE" });
  });

  test("máy chủ lỗi hoặc không gọi được → false (không ném lỗi)", async () => {
    const err = (async () => new Response("{}", { status: 500 })) as unknown as typeof fetch;
    const down = (async () => { throw new TypeError("Failed to fetch"); }) as unknown as typeof fetch;
    expect(await deleteThread(ID, { baseUrl: "", fetch: err })).toBe(false);
    expect(await deleteThread(ID, { baseUrl: "", fetch: down })).toBe(false);
  });
});
