import { fireEvent, render, screen } from "@testing-library/react";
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

  // Ô nhập nhiều dòng + B11 (PLAN - Tinh nang con thieu (v1), 3.3)
  const setup = () => {
    const onSend = vi.fn();
    render(<Composer busy={false} waitSeconds={0} onSend={onSend} onStop={vi.fn()} />);
    return onSend;
  };

  test("Shift+Enter xuống dòng, Enter gửi cả câu nhiều dòng", async () => {
    const onSend = setup();
    await userEvent.type(box(), "Điểm IT1{Shift>}{Enter}{/Shift}và IT2?");
    expect(onSend).not.toHaveBeenCalled();
    expect(box()).toHaveValue("Điểm IT1\nvà IT2?");
    await userEvent.type(box(), "{Enter}");
    expect(onSend).toHaveBeenCalledWith("Điểm IT1\nvà IT2?");
  });

  test("Enter lúc đang ghép chữ (bộ gõ tiếng Việt) không gửi", () => {
    const onSend = setup();
    fireEvent.change(box(), { target: { value: "Học phí" } });
    fireEvent.keyDown(box(), { key: "Enter", isComposing: true });
    fireEvent.keyDown(box(), { key: "Enter", keyCode: 229 });
    expect(onSend).not.toHaveBeenCalled();
    fireEvent.keyDown(box(), { key: "Enter" });
    expect(onSend).toHaveBeenCalledWith("Học phí");
  });

  test("bộ đếm chỉ hiện từ 800 ký tự", () => {
    setup();
    fireEvent.change(box(), { target: { value: "a".repeat(799) } });
    expect(screen.queryByText(/\/1\.000/)).toBeNull();
    fireEvent.change(box(), { target: { value: "a".repeat(850) } });
    expect(screen.getByText("850/1.000")).toBeInTheDocument();
  });

  test("dán quá 1.000 ký tự: cắt còn 1.000 và báo", () => {
    setup();
    fireEvent.change(box(), { target: { value: "b".repeat(1200) } });
    expect((box() as HTMLTextAreaElement).value).toHaveLength(1000);
    expect(screen.getByText("Đã cắt còn 1.000 ký tự")).toBeInTheDocument();
    fireEvent.change(box(), { target: { value: "ngắn" } });
    expect(screen.queryByText("Đã cắt còn 1.000 ký tự")).toBeNull();
  });

  test("cắt theo ký tự thật, không làm vỡ emoji (review 2026-12-01)", () => {
    setup();
    fireEvent.change(box(), { target: { value: "a".repeat(999) + "👋b" } });
    expect((box() as HTMLTextAreaElement).value).toBe("a".repeat(999) + "👋");
    expect(screen.getByText("Đã cắt còn 1.000 ký tự")).toBeInTheDocument();
  });
});
