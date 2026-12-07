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

  test("409 (hội thoại vừa dừng, máy chủ chưa nhả khoá): chờ rồi thử lại, được thì true", async () => {
    const codes = [409, 409, 204];
    const f = vi.fn(async () => new Response(null, { status: codes.shift() }));
    const waits: number[] = [];
    const sleep = async (ms: number) => { waits.push(ms); };
    expect(await deleteThread(ID, { baseUrl: "", fetch: f as unknown as typeof fetch, sleep })).toBe(true);
    expect(f).toHaveBeenCalledTimes(3);
    expect(waits).toEqual([1000, 2000]);
  });

  test("429: chờ theo Retry-After (tối đa 10 s); vẫn bận sau 3 lần thì false", async () => {
    const f = vi.fn(async () => new Response("{}", { status: 429, headers: { "Retry-After": "30" } }));
    const waits: number[] = [];
    const sleep = async (ms: number) => { waits.push(ms); };
    expect(await deleteThread(ID, { baseUrl: "", fetch: f as unknown as typeof fetch, sleep })).toBe(false);
    expect(f).toHaveBeenCalledTimes(3);
    expect(waits).toEqual([10000, 10000]);
  });
});
