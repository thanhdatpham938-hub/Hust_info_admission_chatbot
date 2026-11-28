import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { Markdown } from "@/components/Citation/Markdown";

const CIT = [{ n: 1, title: "Quy chế đào tạo", url: "https://ctt.hust.edu.vn/qc.pdf", location: "Điều 19" }];

describe("Markdown câu trả lời", () => {
  test("bảng markdown hiện thành bảng", () => {
    render(<Markdown text={"| Phương thức | Điểm |\n|---|---|\n| THPT | 29,19 |"} citations={[]} />);
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "29,19" })).toBeInTheDocument();
  });

  test("xuống dòng đơn của khối Nguồn được giữ", () => {
    const { container } = render(<Markdown text={"Nguồn:\n[1] A — https://a.vn\n[2] B — https://b.vn"} citations={[]} />);
    expect(container.querySelectorAll("br")).toHaveLength(2);
  });

  test("[n] có trong citations thành link mở tab mới, có tên nguồn khi rê chuột", () => {
    render(<Markdown text="Bị cảnh báo khi nợ quá 8 tín chỉ [1]." citations={CIT} />);
    const a = screen.getByRole("link", { name: "[1]" });
    expect(a).toHaveAttribute("href", CIT[0].url);
    expect(a).toHaveAttribute("target", "_blank");
    expect(a).toHaveAttribute("rel", "noopener noreferrer");
    expect(a).toHaveAttribute("title", "Quy chế đào tạo — Điều 19");
  });

  test("[n] không có trong citations để chữ thường", () => {
    render(<Markdown text="Câu có [7] lạ." citations={CIT} />);
    expect(screen.queryByRole("link")).toBeNull();
    expect(screen.getByText(/\[7\]/)).toBeInTheDocument();
  });

  test("URL trần dài (khối Nguồn) chỉ hiện tên miền, vẫn trỏ đúng URL đầy đủ", () => {
    const url = "https://ts.hust.edu.vn/tin-tuc/diem-chuan-cao-nhat-dh-bach-khoa-ha-noi-2025";
    render(<Markdown text={`Nguồn:\n[1] Bài công bố — ${url}`} citations={[]} />);
    const a = screen.getByRole("link", { name: "ts.hust.edu.vn/…" });
    expect(a).toHaveAttribute("href", url);
  });

  test.each(["https://", "http://[x", "https://a:b:c"])("link sai dạng (%s) hiện chữ thường, không vỡ trang", (href) => {
    render(<Markdown text={`Xem [tại đây](<${href}>) nhé.`} citations={[]} />);
    expect(screen.getByText(/tại đây/)).toBeInTheDocument();
    expect(screen.queryByRole("link")).toBeNull();
  });

  test("link không phải http/https không bấm được", () => {
    render(<Markdown text="[bấm](javascript:alert(1))" citations={[]} />);
    expect(screen.queryByRole("link")).toBeNull();
  });
});
