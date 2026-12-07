// B08 (PLAN - Dot 3 buoc D): xoá hội thoại có hỏi xác nhận, xoá cả ở máy chủ.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, test, vi } from "vitest";
import { ChatApp } from "@/components/ChatApp";
import { createMockFetch } from "@/lib/mockApi";

const Q = "Học phí ngành IT1 năm 2026?";
const history = () => screen.getByRole("navigation", { name: "Lịch sử trò chuyện" });

/** fetch mock + ghi lại các lần DELETE; serverDown: DELETE trả 500. */
function setup(serverDown = false) {
  const mock = createMockFetch({ delayMs: 0 });
  const deletes: string[] = [];
  const f = (async (url: string, init?: RequestInit) => {
    if (init?.method === "DELETE") {
      deletes.push(String(url));
      if (serverDown) return new Response("{}", { status: 500 });
    }
    return mock(url, init);
  }) as typeof fetch;
  render(<ChatApp fetchImpl={f} baseUrl="" mode="mock" />);
  return deletes;
}

async function askOnce() {
  await userEvent.click(screen.getByRole("button", { name: /Học phí/ }));
  // mức chờ 5 s: chạy cả bộ song song thì lượt đầu của file có lúc > 1 s (mặc định) — từng hỏng chập chờn
  await within(history()).findByRole("button", { name: Q }, { timeout: 5000 });
}

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
});

describe("xoá hội thoại", () => {
  test("bấm huỷ ở hộp xác nhận: không xoá gì", async () => {
    const deletes = setup();
    await askOnce();
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    await userEvent.click(within(history()).getByRole("button", { name: `Xoá "${Q}"` }));
    expect(confirm).toHaveBeenCalledWith(expect.stringMatching(/Không khôi phục được/));
    expect(within(history()).getByRole("button", { name: Q })).toBeInTheDocument();
    expect(deletes).toEqual([]);
  });

  test("đồng ý: xoá ở lịch sử và gọi DELETE lên máy chủ đúng mã hội thoại", async () => {
    const deletes = setup();
    await askOnce();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    await userEvent.click(within(history()).getByRole("button", { name: `Xoá "${Q}"` }));
    expect(within(history()).queryByRole("button", { name: Q })).toBeNull();
    expect(deletes).toHaveLength(1);
    expect(deletes[0]).toMatch(/^\/api\/threads\/[0-9a-f-]{36}$/);
    expect(screen.queryByText(/Chưa xoá được trên máy chủ/)).toBeNull();
  });

  test("máy chủ lỗi: vẫn xoá ở máy và báo sẽ tự xoá sau 30 ngày", async () => {
    setup(true);
    await askOnce();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    await userEvent.click(within(history()).getByRole("button", { name: `Xoá "${Q}"` }));
    expect(within(history()).queryByRole("button", { name: Q })).toBeNull();
    expect(await screen.findByText(/Chưa xoá được trên máy chủ.*30 ngày/)).toBeInTheDocument();
  });
});
