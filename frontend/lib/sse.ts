import type { StreamEvent } from "./types";

/** Một khối SSE (các dòng giữa hai dòng trống) → sự kiện. null: khối chỉ có chú thích (": ping") hoặc thiếu phần. */
function parseBlock(block: string): StreamEvent | null {
  let event = "";
  const data: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, "")); // chuẩn SSE: nhiều dòng data nối bằng \n
  }
  if (!event || !data.length) return null;
  return { event, data: JSON.parse(data.join("\n")) } as StreamEvent;
}

/** Đọc luồng text/event-stream của /api/chat/stream thành từng sự kiện (PLAN - Frontend S1). */
export async function* parseSSE(stream: ReadableStream<Uint8Array>): AsyncGenerator<StreamEvent> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    buf += done ? decoder.decode() : decoder.decode(value, { stream: true });
    // proxy có thể đổi xuống dòng thành \r\n (hoặc \r): đưa về \n trước khi tách khối. \r ở cuối mẩu thì giữ lại
    // chờ mẩu sau: có thể là nửa đầu của \r\n, đổi ngay thành \n sẽ tạo dòng trống giả
    const hold = !done && buf.endsWith("\r") ? "\r" : "";
    buf = buf.slice(0, buf.length - hold.length).replace(/\r\n?/g, "\n");
    let cut;
    while ((cut = buf.indexOf("\n\n")) >= 0) {
      const ev = parseBlock(buf.slice(0, cut));
      buf = buf.slice(cut + 2);
      if (ev) yield ev;
    }
    buf += hold;
    if (done) break;
  }
  const last = buf.trim() && parseBlock(buf); // sự kiện cuối không có dòng trống phía sau
  if (last) yield last;
}
