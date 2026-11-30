import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";
import { MessageList } from "@/components/Chat/Messages";
import type { BotMessage, Message } from "@/lib/chat";

const bot = (over: Partial<BotMessage>): BotMessage => ({
  id: "b1", role: "bot", text: "", pending: false, step: null, citations: [], clarification: null,
  metadata: null, error: null, stopped: false, ...over,
});
const CHOICES = [
  { code: "TE-E2", name: "Kỹ thuật Ô tô (CT tiên tiến)" },
  { code: "TE1", name: "Kỹ thuật Ô tô" },
];
const ANSWER =
  '"kỹ thuật ô tô" có thể là một trong các ngành sau, bạn muốn hỏi cái nào?\n1. TE-E2 – Kỹ thuật Ô tô (CT tiên tiến)\n' +
  "2. TE1 – Kỹ thuật Ô tô\nBạn có thể bấm chọn, gõ mã hoặc số thứ tự.";

const list = (messages: Message[], onRetry = vi.fn()) =>
  render(<MessageList messages={messages} activeChoicesId="b1" busy={false} onPick={vi.fn()} onRetry={onRetry} />);

describe("bong bóng tin nhắn", () => {
  test("hỏi lại có prompt: hiện prompt + thẻ, không hiện danh sách đánh số lần hai", () => {
    const prompt = '"kỹ thuật ô tô" có thể là một trong các ngành sau, bạn muốn hỏi cái nào?\nBạn có thể bấm chọn, gõ mã hoặc số thứ tự.';
    list([bot({ text: ANSWER, clarification: { mention: "kỹ thuật ô tô", choices: CHOICES, prompt } })]);
    expect(screen.getByText(/bạn muốn hỏi cái nào/)).toBeInTheDocument();
    expect(screen.queryByText(/TE-E2 – Kỹ thuật/)).toBeNull();
    expect(screen.getAllByRole("button")).toHaveLength(2);
  });

  test("hỏi lại không có prompt (lịch sử cũ): hiện nguyên answer", () => {
    list([bot({ text: ANSWER, clarification: { mention: "kỹ thuật ô tô", choices: CHOICES } })]);
    expect(screen.getByText(/TE-E2 – Kỹ thuật/)).toBeInTheDocument();
  });

  test("Thử lại ở lượt bấm thẻ gửi lại cả mã lựa chọn", async () => {
    const onRetry = vi.fn();
    list(
      [
        { id: "u1", role: "user", text: "TE1 – Kỹ thuật Ô tô", choice: "TE1" },
        bot({ text: "Không kết nối được máy chủ", error: { error_code: "NETWORK_ERROR", message: "x" } }),
      ],
      onRetry,
    );
    await userEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    expect(onRetry).toHaveBeenCalledWith("TE1 – Kỹ thuật Ô tô", "TE1");
  });

  // B07 (PLAN - B06 B07): lỗi OpenAI / DB trong graph về bằng `final` (HTTP 200, metadata.error_code), không qua `error`
  const meta = (error_code: string | null) => ({
    intent: "UNKNOWN", language: "vi", error_code, fallback_reason: "llm_error", used_template: false, rewrites: 0,
  });
  const ask = { id: "u1", role: "user" as const, text: "Điểm IT1 2025?" };

  test.each(["LLM_ERROR", "DATABASE_ERROR"])("final mang %s: có nút Thử lại, bấm gửi lại câu hỏi", async (code) => {
    const onRetry = vi.fn();
    list([ask, bot({ text: "Xin lỗi, mình đang không xử lý được câu hỏi lúc này.", metadata: meta(code) })], onRetry);
    await userEvent.click(screen.getByRole("button", { name: "Thử lại" }));
    expect(onRetry).toHaveBeenCalledWith("Điểm IT1 2025?", null);
  });

  test("final bình thường hoặc INVALID_REQUEST: không có nút Thử lại", () => {
    list([ask, bot({ text: "Điểm chuẩn IT1 năm 2025 là 29,19.", metadata: meta(null) })]);
    expect(screen.queryByRole("button", { name: "Thử lại" })).toBeNull();
    list([ask, bot({ id: "b2", text: "Vui lòng hỏi từng ngành.", metadata: meta("INVALID_REQUEST") })]);
    expect(screen.queryByRole("button", { name: "Thử lại" })).toBeNull();
  });

  test("lỗi LLM ở tin cũ (không phải tin cuối): không có nút Thử lại", () => {
    list([
      ask, bot({ text: "Xin lỗi…", metadata: meta("LLM_ERROR") }),
      { id: "u2", role: "user", text: "Học phí IT1?" }, bot({ id: "b3", text: "Học phí…", metadata: meta(null) }),
    ]);
    expect(screen.queryByRole("button", { name: "Thử lại" })).toBeNull();
  });
});

// Nút sao chép (PLAN - Tinh nang con thieu (v1), 3.2): chép nguyên văn cả khối Nguồn, chỉ ở tin đã xong.
describe("nút sao chép", () => {
  const DONE = "Điểm chuẩn IT1 năm 2025 là **29,19** [1].\n\nNguồn:\n[1] Điểm chuẩn — https://ts.hust.edu.vn/diem-chuan";

  test("tin đã xong: bấm chép nguyên văn markdown kể cả Nguồn, nút đổi thành Đã chép", async () => {
    const user = userEvent.setup();
    list([bot({ text: DONE })]);
    await user.click(screen.getByRole("button", { name: "Sao chép câu trả lời" }));
    expect(await navigator.clipboard.readText()).toBe(DONE);
    expect(screen.getByRole("button", { name: "Đã chép" })).toBeInTheDocument();
  });

  test("tin đang chờ, tin hỏi lại có thẻ chọn: không có nút", () => {
    userEvent.setup();
    list([bot({ text: "Điểm chuẩn", pending: true })]);
    expect(screen.queryByRole("button", { name: "Sao chép câu trả lời" })).toBeNull();
    list([bot({ id: "b2", text: ANSWER, clarification: { mention: "kỹ thuật ô tô", choices: CHOICES } })]);
    expect(screen.queryByRole("button", { name: "Sao chép câu trả lời" })).toBeNull();
  });

  test("tin đã dừng giữa chừng, tin lỗi LLM trong graph: không có nút (review 2026-12-01)", () => {
    userEvent.setup();
    list([bot({ text: "Điểm chuẩn IT1 năm", stopped: true })]);
    expect(screen.queryByRole("button", { name: "Sao chép câu trả lời" })).toBeNull();
    const llmError = {
      intent: "UNKNOWN", language: "vi", error_code: "LLM_ERROR", fallback_reason: "llm_error", used_template: false,
      rewrites: 0,
    };
    list([bot({ id: "b2", text: "Xin lỗi…", metadata: llmError })]);
    expect(screen.queryByRole("button", { name: "Sao chép câu trả lời" })).toBeNull();
  });

  test("trình duyệt không có clipboard: ẩn nút", () => {
    const original = Object.getOwnPropertyDescriptor(navigator, "clipboard");
    Object.defineProperty(navigator, "clipboard", { value: undefined, configurable: true });
    try {
      list([bot({ text: DONE })]);
      expect(screen.queryByRole("button", { name: "Sao chép câu trả lời" })).toBeNull();
    } finally {
      if (original) Object.defineProperty(navigator, "clipboard", original);
    }
  });
});
