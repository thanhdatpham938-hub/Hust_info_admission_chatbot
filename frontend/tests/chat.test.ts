import { describe, expect, test } from "vitest";
import { activeChoicesId, chatReducer, emptyChat, type ChatState } from "@/lib/chat";
import type { ChatResponse, StreamEvent } from "@/lib/types";

const send = (s: ChatState, text: string, n = 1) =>
  chatReducer(s, { type: "send", userId: `u${n}`, botId: `b${n}`, text });
const ev = (s: ChatState, e: StreamEvent) => chatReducer(s, { type: "stream", event: e });

describe("chatReducer", () => {
  test("gửi câu hỏi: thêm bong bóng người dùng, bong bóng bot đang chờ, khoá ô nhập", () => {
    const s = send(emptyChat("t1"), "Điểm chuẩn IT1 2025?");
    expect(s.busy).toBe(true);
    expect(s.messages).toEqual([
      { id: "u1", role: "user", text: "Điểm chuẩn IT1 2025?" },
      expect.objectContaining({ id: "b1", role: "bot", text: "", pending: true, step: null }),
    ]);
  });

  test("lượt văn bản: status → token → replace → token → final thay chữ đã stream → done mở ô nhập", () => {
    let s = send(emptyChat("t1"), "Khi nào bị cảnh báo học tập?");
    s = ev(s, { event: "status", data: { step: "writing" } });
    expect(bot(s)).toMatchObject({ step: "writing", text: "" });

    s = ev(s, { event: "token", data: { text: "Sinh viên bị " } });
    s = ev(s, { event: "token", data: { text: "cảnh báo" } });
    expect(bot(s).text).toBe("Sinh viên bị cảnh báo");

    s = ev(s, { event: "replace", data: { reason: "verify_failed" } });
    expect(bot(s).text).toBe("");

    s = ev(s, { event: "token", data: { text: "Bản viết lại" } });
    s = ev(s, { event: "final", data: FINAL });
    expect(bot(s)).toMatchObject({
      text: FINAL.answer, pending: false, step: null, citations: FINAL.citations, metadata: FINAL.metadata,
    });
    expect(s.busy).toBe(true); // chưa có done

    s = ev(s, { event: "done", data: {} });
    expect(s.busy).toBe(false);
  });

  test("error: bong bóng bot hiện câu xin lỗi của backend, hết trạng thái chờ", () => {
    let s = send(emptyChat("t1"), "abc");
    s = ev(s, { event: "status", data: { step: "routing" } });
    const err = { error_code: "INTERNAL_ERROR" as const, message: "Lỗi hệ thống", answer: "Xin lỗi, hệ thống đang gặp sự cố." };
    s = ev(s, { event: "error", data: err });
    expect(bot(s)).toMatchObject({ text: err.answer, pending: false, step: null, error: err });
  });

  test("error không có answer: hiện message", () => {
    let s = send(emptyChat("t1"), "abc");
    s = ev(s, { event: "error", data: { error_code: "RATE_LIMITED", message: "Bạn gửi quá 20 câu mỗi phút." } });
    expect(bot(s).text).toBe("Bạn gửi quá 20 câu mỗi phút.");
  });

  test("bấm Dừng: giữ chữ đã hiện, đánh dấu đã dừng, mở ô nhập", () => {
    let s = send(emptyChat("t1"), "abc");
    s = ev(s, { event: "token", data: { text: "Sinh viên" } });
    s = chatReducer(s, { type: "abort" });
    expect(bot(s)).toMatchObject({ text: "Sinh viên", pending: false, step: null, stopped: true });
    expect(s.busy).toBe(false);
  });

  test("thẻ lựa chọn chỉ bấm được ở tin bot cuối, khoá khi đang chờ và khi đã có tin mới", () => {
    const clar = { mention: "kỹ thuật ô tô", choices: [{ code: "TE1", name: "Kỹ thuật Ô tô" }, { code: "TE-E2", name: "Kỹ thuật Ô tô (CT tiên tiến)" }] };
    let s = send(emptyChat("t1"), "Điểm chuẩn kỹ thuật ô tô?");
    s = ev(s, { event: "final", data: { ...FINAL, clarification: clar } });
    expect(activeChoicesId(s)).toBeNull(); // chưa có done: vẫn đang chờ
    s = ev(s, { event: "done", data: {} });
    expect(activeChoicesId(s)).toBe("b1");

    s = send(s, "TE1 – Kỹ thuật Ô tô", 2);
    expect(activeChoicesId(s)).toBeNull();
  });

  test("final kèm câu gợi ý thì lưu vào tin bot; final cũ không có trường này thì là mảng rỗng", () => {
    let s = send(emptyChat("t1"), "Điểm IT1?");
    s = ev(s, { event: "final", data: { ...FINAL, suggestions: ["Học phí ngành IT1?"] } });
    expect(bot(s).suggestions).toEqual(["Học phí ngành IT1?"]);

    s = send(s, "abc", 2);
    s = ev(s, { event: "final", data: FINAL });
    expect(bot(s).suggestions).toEqual([]);
  });

  test("final lưu mã lượt; góp ý đã gửi gắn vào đúng tin theo id (kể cả tin cũ)", () => {
    let s = send(emptyChat("t1"), "Điểm IT1?");
    s = ev(s, { event: "final", data: { ...FINAL, turn_id: "turn-1" } });
    s = ev(s, { event: "done", data: {} });
    expect(bot(s).turnId).toBe("turn-1");
    s = send(s, "abc", 2);
    s = ev(s, { event: "final", data: FINAL });
    expect(bot(s).turnId ?? null).toBeNull(); // log tắt: không có mã → không có nút

    s = chatReducer(s, { type: "feedback", botId: "b1", feedback: { rating: "down", reason: "khac" } });
    const first = s.messages[1];
    expect(first.role === "bot" && first.feedback).toEqual({ rating: "down", reason: "khac" });
  });

  test("load: mở hội thoại khác (hoặc hội thoại mới) thay toàn bộ state, mở ô nhập", () => {
    let s = send(emptyChat("t1"), "abc");
    const old = [{ id: "u9", role: "user" as const, text: "Học phí IT1?" }];
    s = chatReducer(s, { type: "load", threadId: "t2", messages: old });
    expect(s).toEqual({ threadId: "t2", messages: old, busy: false });
  });
});

const bot = (s: ChatState) => {
  const m = s.messages.at(-1)!;
  if (m.role !== "bot") throw new Error("tin cuối không phải của bot");
  return m;
};

const FINAL: ChatResponse = {
  thread_id: "t1",
  answer: "Sinh viên bị cảnh báo học tập khi ... [1]\n\nNguồn:\n[1] Quy chế đào tạo, Điều 19",
  citations: [{ n: 1, title: "Quy chế đào tạo", url: "https://ctt.hust.edu.vn/qc", location: "Điều 19" }],
  clarification: null,
  metadata: {
    intent: "REGULATION_QUERY", language: "vi", error_code: null, fallback_reason: null, used_template: false, rewrites: 1,
  },
};
