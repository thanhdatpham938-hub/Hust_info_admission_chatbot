import { describe, expect, test } from "vitest";
import type { BotMessage, Message } from "@/lib/chat";
import { createHistory, groupByDate } from "@/lib/history";

const user = (id: string, text: string): Message => ({ id, role: "user", text });
const bot = (id: string, text: string, pending = false): BotMessage => ({
  id, role: "bot", text, pending, step: null, citations: [], clarification: null, metadata: null, error: null, stopped: false,
});

let clock = 1_000;
const tick = () => (clock += 1_000);

describe("lịch sử hội thoại", () => {
  test("lưu: tên = câu hỏi đầu (cắt 40 ký tự), hội thoại vừa sửa lên đầu", () => {
    const h = createHistory(localStorage, tick);
    h.save("a", [user("u1", "Điểm chuẩn ngành Khoa học Máy tính năm 2025 là bao nhiêu?"), bot("b1", "29,19")]);
    h.save("b", [user("u2", "Học phí IT1?"), bot("b2", "...")]);
    h.save("a", [user("u1", "Điểm chuẩn ngành Khoa học Máy tính năm 2025 là bao nhiêu?"), bot("b1", "29,19"), user("u3", "Còn 2024?")]);

    const list = h.list();
    expect(list.map((c) => c.id)).toEqual(["a", "b"]);
    expect(list[0].title).toBe("Điểm chuẩn ngành Khoa học Máy tính năm…");
    expect(list[0].messages).toHaveLength(3);

    // đọc lại bằng một kho mới trên cùng localStorage (tải lại trang)
    expect(createHistory(localStorage, tick).list().map((c) => c.id)).toEqual(["a", "b"]);
  });

  test("review đợt 4: chỉ thêm 👍👎 vào tin cũ thì lưu góp ý nhưng KHÔNG đẩy hội thoại lên đầu", () => {
    localStorage.clear();
    const h = createHistory(localStorage, tick);
    h.save("old", [user("u1", "Điểm IT1?"), bot("b1", "29,19")]);
    h.save("new", [user("u2", "Học phí IT1?"), bot("b2", "...")]);
    const before = h.list().find((c) => c.id === "old")!.updatedAt;
    h.save("old", [user("u1", "Điểm IT1?"), { ...bot("b1", "29,19"), feedback: { rating: "up" } }]);

    const list = h.list();
    expect(list.map((c) => c.id)).toEqual(["new", "old"]);
    const old = list.find((c) => c.id === "old")!;
    expect(old.updatedAt).toBe(before);
    expect((old.messages[1] as BotMessage).feedback).toEqual({ rating: "up" });
  });

  test("giữ tối đa 50 hội thoại, bỏ cái cũ nhất", () => {
    const h = createHistory(localStorage, tick);
    for (let i = 0; i < 52; i++) h.save(`c${i}`, [user("u", `câu ${i}`), bot("b", "trả lời")]);
    const ids = h.list().map((c) => c.id);
    expect(ids).toHaveLength(50);
    expect(ids).not.toContain("c0");
    expect(ids).not.toContain("c1");
    expect(ids[0]).toBe("c51");
  });

  test("không lưu câu đang chờ (bong bóng bot chưa có final) và câu hỏi đi kèm nó", () => {
    const h = createHistory(localStorage, tick);
    h.save("a", [user("u1", "Câu 1"), bot("b1", "Trả lời 1"), user("u2", "Câu 2"), bot("b2", "Sinh vi", true)]);
    expect(h.list()[0].messages.map((m) => m.id)).toEqual(["u1", "b1"]);
  });

  test("lưu lại y nguyên (chỉ mở xem hội thoại cũ) thì không đổi thời gian, không nhảy lên đầu", () => {
    const h = createHistory(localStorage, tick);
    const a = [user("u1", "Câu A"), bot("b1", "Trả lời A")];
    h.save("a", a);
    h.save("b", [user("u2", "Câu B"), bot("b2", "Trả lời B")]);
    const before = h.list().find((c) => c.id === "a")!.updatedAt;
    h.save("a", a);
    expect(h.list().map((c) => c.id)).toEqual(["b", "a"]);
    expect(h.list().find((c) => c.id === "a")!.updatedAt).toBe(before);
  });

  test("lượt bấm Dừng không lưu (backend cũng không ghi lượt đó)", () => {
    const h = createHistory(localStorage, tick);
    const stopped: Message = { ...bot("b2", "Sinh vi"), stopped: true };
    h.save("a", [user("u1", "Câu 1"), bot("b1", "Trả lời 1"), user("u2", "Câu 2"), stopped, user("u3", "Câu 3"), bot("b3", "Trả lời 3")]);
    expect(h.list()[0].messages.map((m) => m.id)).toEqual(["u1", "b1", "u3", "b3"]);

    h.save("x", [user("u9", "Hỏi rồi dừng ngay"), { ...bot("b9", ""), stopped: true }]);
    expect(h.list().map((c) => c.id)).not.toContain("x");
  });

  test("hội thoại chưa có câu trả lời nào thì không lưu", () => {
    const h = createHistory(localStorage, tick);
    h.save("a", [user("u1", "Câu 1"), bot("b1", "", true)]);
    expect(h.list()).toEqual([]);
  });

  test("xoá hội thoại", () => {
    const h = createHistory(localStorage, tick);
    h.save("a", [user("u1", "x"), bot("b1", "y")]);
    h.save("b", [user("u2", "x"), bot("b2", "y")]);
    h.remove("a");
    expect(h.list().map((c) => c.id)).toEqual(["b"]);
  });

  test("dữ liệu hỏng hoặc localStorage lỗi (ẩn danh, đầy): không vỡ, coi như trống", () => {
    localStorage.setItem("hust-chat:v1", "{không phải json");
    expect(createHistory(localStorage, tick).list()).toEqual([]);

    const broken = { getItem: () => { throw new Error("SecurityError"); }, setItem: () => { throw new Error("QuotaExceeded"); } } as unknown as Storage;
    const h = createHistory(broken, tick);
    expect(() => h.save("a", [user("u1", "x"), bot("b1", "y")])).not.toThrow();
    expect(h.list()).toEqual([]);
  });

  test("nhóm theo ngày theo giờ máy người dùng; nhóm trống bị ẩn", () => {
    const now = new Date(2026, 10, 28, 9, 0).getTime(); // 28/11/2026 9:00
    const conv = (id: string, d: Date) => ({ id, title: id, createdAt: 0, updatedAt: d.getTime(), messages: [] });
    const groups = groupByDate(
      [
        conv("sang-nay", new Date(2026, 10, 28, 0, 5)),
        conv("toi-qua", new Date(2026, 10, 27, 23, 50)),
        conv("tuan-truoc", new Date(2026, 10, 22, 10, 0)),
        conv("thang-truoc", new Date(2026, 9, 1)),
      ],
      now,
    );
    expect(groups.map((g) => [g.label, g.items.map((c) => c.id)])).toEqual([
      ["Hôm nay", ["sang-nay"]],
      ["7 ngày qua", ["toi-qua", "tuan-truoc"]],
      ["Cũ hơn", ["thang-truoc"]],
    ]);
    expect(groupByDate([conv("x", new Date(2026, 10, 28, 8))], now).map((g) => g.label)).toEqual(["Hôm nay"]);
  });
});
