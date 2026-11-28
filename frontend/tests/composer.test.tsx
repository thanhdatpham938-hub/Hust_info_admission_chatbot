import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";
import { Composer } from "@/components/Chat/Composer";

const box = () => screen.getByRole("textbox", { name: "Nhập câu hỏi cho Hút con" });

describe("ô nhập câu hỏi", () => {
  test("Enter gửi câu đã cắt khoảng trắng rồi xoá ô; câu rỗng không gửi", async () => {
    const onSend = vi.fn();
    render(<Composer busy={false} waitSeconds={0} onSend={onSend} onStop={vi.fn()} />);
    await userEvent.type(box(), "   {Enter}");
    expect(onSend).not.toHaveBeenCalled();
    await userEvent.type(box(), "  Học phí IT1?  {Enter}");
    expect(onSend).toHaveBeenCalledWith("Học phí IT1?");
    expect(box()).toHaveValue("");
  });

  test("đang chờ: nút Dừng thay nút Gửi, Enter không gửi thêm, gõ trước vẫn được", async () => {
    const onSend = vi.fn();
    const onStop = vi.fn();
    render(<Composer busy waitSeconds={0} onSend={onSend} onStop={onStop} />);
    await userEvent.type(box(), "Câu tiếp{Enter}");
    expect(onSend).not.toHaveBeenCalled();
    expect(box()).toHaveValue("Câu tiếp");
    await userEvent.click(screen.getByRole("button", { name: "Dừng trả lời" }));
    expect(onStop).toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Gửi câu hỏi" })).toBeNull();
  });

  test("bị giới hạn tần suất: nút gửi khoá, báo số giây còn lại", async () => {
    const onSend = vi.fn();
    render(<Composer busy={false} waitSeconds={12} onSend={onSend} onStop={vi.fn()} />);
    await userEvent.type(box(), "abc{Enter}");
    expect(onSend).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Gửi câu hỏi" })).toBeDisabled();
    expect(screen.getByText(/12 giây/)).toBeInTheDocument();
  });
});
