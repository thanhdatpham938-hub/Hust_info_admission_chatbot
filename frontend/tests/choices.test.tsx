import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";
import { ChoiceCards } from "@/components/ClarificationPrompt/ChoiceCards";

const CLAR = {
  mention: "kỹ thuật ô tô",
  choices: [
    { code: "TE-E2", name: "Kỹ thuật Ô tô (CT tiên tiến)" },
    { code: "TE1", name: "Kỹ thuật Ô tô" },
  ],
};

describe("thẻ lựa chọn khi bot hỏi lại", () => {
  test("mỗi lựa chọn một thẻ (mã + tên); bấm thì trả đúng lựa chọn", async () => {
    const onPick = vi.fn();
    render(<ChoiceCards clarification={CLAR} active onPick={onPick} />);
    const cards = screen.getAllByRole("button");
    expect(cards).toHaveLength(2);
    await userEvent.click(screen.getByRole("button", { name: /TE1\s*Kỹ thuật Ô tô$/ }));
    expect(onPick).toHaveBeenCalledWith({ code: "TE1", name: "Kỹ thuật Ô tô" });
  });

  test("thẻ có số thứ tự, để gõ số (\"2\") vẫn hiểu được khi chữ không còn danh sách đánh số", () => {
    render(<ChoiceCards clarification={CLAR} active onPick={vi.fn()} />);
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual([
      "1 · TE-E2Kỹ thuật Ô tô (CT tiên tiến)",
      "2 · TE1Kỹ thuật Ô tô",
    ]);
  });

  test("thẻ của tin cũ bị khoá", async () => {
    const onPick = vi.fn();
    render(<ChoiceCards clarification={CLAR} active={false} onPick={onPick} />);
    for (const b of screen.getAllByRole("button")) expect(b).toBeDisabled();
  });
});
