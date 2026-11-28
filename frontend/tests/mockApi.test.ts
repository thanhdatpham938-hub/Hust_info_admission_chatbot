import { describe, expect, test } from "vitest";
import { streamChat } from "@/lib/api";
import { createMockFetch } from "@/lib/mockApi";
import type { ChatResponse, StreamEvent } from "@/lib/types";

async function ask(message: string, choice: string | null = null) {
  const out: StreamEvent[] = [];
  const req = { thread_id: "00000000-0000-4000-8000-000000000001", message, choice };
  for await (const e of streamChat(req, { baseUrl: "", fetch: createMockFetch({ delayMs: 0 }) })) out.push(e);
  return out;
}
const names = (evs: StreamEvent[]) => evs.map((e) => e.event);
const finalOf = (evs: StreamEvent[]) => evs.find((e) => e.event === "final")!.data as ChatResponse;

describe("mock API (đi qua streamChat thật)", () => {
  test("câu số liệu: chỉ có status rồi final có bảng, không có token", async () => {
    const evs = await ask("Điểm chuẩn ngành IT1 năm 2025?");
    expect(names(evs)).toEqual(["meta", "status", "status", "status", "status", "final", "done"]);
    expect(finalOf(evs).answer).toContain("| Phương thức |");
    expect(finalOf(evs).citations.length).toBeGreaterThan(0);
  });

  test("câu văn bản: có token, final mang câu chốt kèm khối Nguồn", async () => {
    const evs = await ask("Sinh viên bị cảnh báo học tập khi nào?");
    expect(names(evs)).toContain("token");
    expect(finalOf(evs).answer).toContain("Nguồn:");
  });

  test("câu mơ hồ: final có clarification; bấm thẻ (choice) thì không có bước routing", async () => {
    const first = await ask("Điểm chuẩn kỹ thuật ô tô 2025?");
    expect(finalOf(first).clarification?.choices.map((c) => c.code)).toEqual(["TE-E2", "TE1"]);
    expect(finalOf(first).clarification?.prompt).toBe(
      '"kỹ thuật ô tô" có thể là một trong các ngành sau, bạn muốn hỏi cái nào?\nBạn có thể bấm chọn, gõ mã hoặc số thứ tự.',
    );

    const picked = await ask("TE1 – Kỹ thuật Ô tô", "TE1");
    const steps = picked.filter((e) => e.event === "status").map((e) => (e.data as { step: string }).step);
    expect(steps).not.toContain("routing");
    expect(finalOf(picked).answer).toContain("TE1");
  });

  test("lệnh thử lỗi: /429 trả HTTP 429, /loi trả sự kiện error giữa luồng", async () => {
    expect((await ask("/429"))[0]).toMatchObject({ event: "error", data: { error_code: "RATE_LIMITED", retry_after: 20 } });
    const evs = await ask("/loi");
    expect(names(evs)).toEqual(["meta", "status", "error", "done"]);
  });

  test("4 câu gợi ý ở màn chào đều có kịch bản riêng (không rơi vào câu ngoài phạm vi)", async () => {
    const tuition = finalOf(await ask("Học phí ngành IT1 năm 2026?"));
    expect(tuition.answer).toContain("28 - 40 triệu đồng/năm");
    const ielts = finalOf(await ask("IELTS 6.5 quy đổi được bao nhiêu điểm?"));
    expect(ielts.answer).toContain("9,5");
    for (const r of [tuition, ielts]) expect(r.metadata.intent).not.toBe("GENERAL_OFF_TOPIC");
  });

  test("câu khác: câu mẫu ngoài phạm vi", async () => {
    expect(finalOf(await ask("Thời tiết Hà Nội hôm nay?")).metadata.intent).toBe("GENERAL_OFF_TOPIC");
  });
});
