import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";
import { ChatApp } from "@/components/ChatApp";
import { createMockFetch } from "@/lib/mockApi";

const app = () => render(<ChatApp fetchImpl={createMockFetch({ delayMs: 0 })} baseUrl="" mode="mock" />);
const history = () => screen.getByRole("navigation", { name: "Lịch sử trò chuyện" });

describe("trang chat (chế độ mock)", () => {
  test("hỏi → trả lời → cuộc trò chuyện mới → mở lại hội thoại cũ từ lịch sử", async () => {
    app();
    expect(screen.getByRole("heading", { name: /Chào bạn, mình là Hút con/ })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /Học phí/ }));
    expect(await screen.findByText(/28 - 40 triệu đồng\/năm/)).toBeInTheDocument();
    expect(screen.getByText("Học phí ngành IT1 năm 2026?")).toBeInTheDocument(); // bong bóng người dùng
    expect(screen.queryByRole("heading", { name: /Chào bạn/ })).toBeNull();

    // hội thoại đã vào lịch sử
    const item = await within(history()).findByRole("button", { name: "Học phí ngành IT1 năm 2026?" });

    await userEvent.click(within(history()).getByRole("button", { name: "Cuộc trò chuyện mới" }));
    expect(screen.getByRole("heading", { name: /Chào bạn/ })).toBeInTheDocument();

    await userEvent.click(item);
    expect(screen.getByText(/28 - 40 triệu đồng\/năm/)).toBeInTheDocument();
  });

  test("đang bị giới hạn tần suất (429): thẻ gợi ý ở màn chào cũng không gửi được", async () => {
    app();
    await userEvent.type(screen.getByRole("textbox", { name: "Nhập câu hỏi cho Hút con" }), "/429{Enter}");
    expect(await screen.findByText(/chờ 20 giây/)).toBeInTheDocument();
    await userEvent.click(within(history()).getByRole("button", { name: "Cuộc trò chuyện mới" }));
    const card = screen.getByRole("button", { name: /Học phí/ });
    expect(card).toBeDisabled();
    await userEvent.click(card);
    expect(screen.queryByText("Học phí ngành IT1 năm 2026?")).toBeNull();
  });

  test("live mà backend tắt: cột thông tin báo không kết nối được, không treo ở 'đang kiểm tra'", async () => {
    const down = (async () => { throw new TypeError("Failed to fetch"); }) as unknown as typeof fetch;
    render(<ChatApp fetchImpl={down} baseUrl="http://127.0.0.1:8765" mode="live" />);
    expect(await screen.findByText(/Không kết nối được máy chủ/)).toBeInTheDocument();
  });

  test("câu mơ hồ: bấm thẻ lựa chọn thì gửi mã ngành và nhận câu trả lời", async () => {
    app();
    await userEvent.type(screen.getByRole("textbox", { name: "Nhập câu hỏi cho Hút con" }), "Điểm chuẩn kỹ thuật ô tô 2025?{Enter}");
    const group = await screen.findByRole("group", { name: /kỹ thuật ô tô/ });
    await userEvent.click(within(group).getByRole("button", { name: /TE1\s*Kỹ thuật Ô tô$/ }));
    expect(await screen.findByText("TE1 – Kỹ thuật Ô tô")).toBeInTheDocument();
    expect(await screen.findByText("27,03")).toBeInTheDocument();
    for (const b of within(group).getAllByRole("button")) expect(b).toBeDisabled(); // thẻ cũ bị khoá
  });
});
