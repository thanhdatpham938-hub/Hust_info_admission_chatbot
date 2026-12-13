// 👍👎 đầu cuối (PLAN - Dot 4 Trai nghiem buoc C): ChatApp gửi đúng mã hội thoại + mã lượt, lưu lựa chọn vào lịch sử.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, test } from "vitest";
import { ChatApp } from "@/components/ChatApp";
import { createMockFetch } from "@/lib/mockApi";

afterEach(() => localStorage.clear());

describe("góp ý trong trang chat", () => {
  test("bấm 👍: POST /api/feedback kèm thread_id + turn_id; lựa chọn lưu vào lịch sử", async () => {
    const mock = createMockFetch({ delayMs: 0 });
    const sent: Record<string, string>[] = [];
    const f = (async (url: string, init?: RequestInit) => {
      if (String(url).endsWith("/api/feedback")) sent.push(JSON.parse(String(init?.body)));
      return mock(url, init);
    }) as typeof fetch;
    render(<ChatApp fetchImpl={f} baseUrl="" mode="mock" />);
    await userEvent.click(screen.getByRole("button", { name: /Học phí/ }));
    const nav = screen.getByRole("navigation", { name: "Lịch sử trò chuyện" });
    await within(nav).findByRole("button", { name: "Học phí ngành IT1 năm 2026?" }, { timeout: 5000 });

    await userEvent.click(await screen.findByRole("button", { name: "Hữu ích" }));
    await screen.findByText("Cảm ơn bạn đã góp ý");
    expect(sent).toHaveLength(1);
    expect(sent[0]).toMatchObject({ rating: "up" });
    expect(sent[0].thread_id).toMatch(/^[0-9a-f-]{36}$/);
    expect(sent[0].turn_id).toMatch(/^[0-9a-f-]{36}$/);

    const saved = JSON.stringify(Object.values({ ...localStorage }));
    expect(saved).toContain('\\"feedback\\":{\\"rating\\":\\"up\\"}');
  });
});
