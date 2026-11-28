import { describe, expect, test } from "vitest";
import { parseSSE } from "@/lib/sse";

/** Dựng luồng byte từ các mẩu (string hoặc byte thô), giống mạng trả về từng phần. */
function streamOf(...chunks: (string | Uint8Array)[]): ReadableStream<Uint8Array> {
  const enc = new TextEncoder();
  return new ReadableStream({
    start(c) {
      for (const ch of chunks) c.enqueue(typeof ch === "string" ? enc.encode(ch) : ch);
      c.close();
    },
  });
}

async function collect(s: ReadableStream<Uint8Array>) {
  const out = [];
  for await (const ev of parseSSE(s)) out.push(ev);
  return out;
}

describe("parseSSE", () => {
  test("một sự kiện trọn vẹn", async () => {
    const evs = await collect(streamOf('event: status\ndata: {"step": "routing"}\n\n'));
    expect(evs).toEqual([{ event: "status", data: { step: "routing" } }]);
  });

  test("mẩu bị cắt giữa sự kiện và giữa chữ có dấu vẫn ghép đúng", async () => {
    const bytes = new TextEncoder().encode('event: token\ndata: {"text": "Điểm"}\n\nevent: done\ndata: {}\n\n');
    // cắt sau byte đầu của "Đ" (2 byte UTF-8) và giữa "event: done"
    const i = bytes.indexOf(0xc4) + 1;
    const evs = await collect(streamOf(bytes.slice(0, i), bytes.slice(i, i + 20), bytes.slice(i + 20)));
    expect(evs).toEqual([
      { event: "token", data: { text: "Điểm" } },
      { event: "done", data: {} },
    ]);
  });

  test("proxy đổi xuống dòng thành \\r\\n vẫn đọc được", async () => {
    const evs = await collect(streamOf('event: status\r\ndata: {"step": "routing"}\r\n\r\nevent: done\r\ndata: {}\r\n\r\n'));
    expect(evs.map((e) => e.event)).toEqual(["status", "done"]);
  });

  test("mẩu bị cắt đúng giữa \\r và \\n không tạo dòng trống giả", async () => {
    const evs = await collect(streamOf("event: status\r", '\ndata: {"step": "routing"}\r\n\r\n'));
    expect(evs).toEqual([{ event: "status", data: { step: "routing" } }]);
  });

  test("data nhiều dòng được nối bằng \\n (chuẩn SSE)", async () => {
    const evs = await collect(streamOf('event: token\ndata: {"text":\ndata:  "a"}\n\n'));
    expect(evs).toEqual([{ event: "token", data: { text: "a" } }]);
  });

  test("sự kiện cuối không có dòng trống phía sau vẫn được nhận", async () => {
    const evs = await collect(streamOf('event: done\ndata: {}'));
    expect(evs).toEqual([{ event: "done", data: {} }]);
  });

  test("dòng chú thích của proxy (': ping') bị bỏ qua", async () => {
    const evs = await collect(streamOf(': ping\n\nevent: done\ndata: {}\n\n'));
    expect(evs).toEqual([{ event: "done", data: {} }]);
  });
});
