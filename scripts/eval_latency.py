"""Do thoi gian den chu dau tien (TTFT) va ca luot qua API — PRD 22.1 (PLAN - Dot 2 buoc C do dau cuoi (v1), C3).

Goi /api/chat/stream cua SERVER DANG CHAY (python backend/run.py), doc luong SSE nhu frontend. TTFT = luc nhan su kien
`token` dau tien; luong khong stream (bang so lieu, cau mau) thi = luc nhan `final` (luc nguoi dung thay chu dau tien).
Tuan tu, moi cau mot thread_id moi, bo 1 cau khoi dong. Gap 429 (gioi han 20 luot / phut / IP) -> cho dung Retry-After,
KHONG tinh thoi gian cho. So do tren may local chi la THAM KHAO: PRD do tren moi truong deploy thu nghiem (dot 6).

TON PHI THAT (server goi OpenAI): ~0,03 USD cho ~20 cau. HOI nguoi dung truoc khi chay; chay 1 lan.

Dung: python backend/run.py            (cua so khac)
      python scripts/eval_latency.py [--url http://127.0.0.1:8000]
      -> docs/ghi_chu/<ngay> - Do do tre.md
"""

import argparse
import asyncio
import json
import sys
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WARMUP = "Điểm chuẩn IT2 năm 2024?"
# (luong, cau): cau lay tu cac bo da co, KHONG dung bo giu rieng (chi chay o eval_all --full)
QUESTIONS = [
    ("số liệu", "Điểm chuẩn IT1 năm 2025?"),
    ("số liệu", "Học phí ngành IT2?"),
    ("số liệu", "Chỉ tiêu ngành IT1 năm 2026?"),
    ("số liệu", "Điểm chuẩn ngành Kỹ thuật Ô tô (TE1) năm 2025 theo phương thức TSA là bao nhiêu?"),
    ("số liệu", "Ngành Khoa học dữ liệu và Trí tuệ nhân tạo (IT-E10) lấy điểm chuẩn THPT bao nhiêu?"),
    ("số liệu", "What is the tuition fee for IT1?"),
    ("văn bản", "Sinh viên bị cảnh báo học tập khi nào?"),
    ("văn bản", "Điều kiện để được xét công nhận tốt nghiệp đại học là gì?"),
    ("văn bản", "Học bổng Khuyến khích học tập có những mức nào?"),
    ("văn bản", "Cấu trúc bài thi Đánh giá tư duy (TSA) gồm những phần nào?"),
    ("văn bản", "Thời gian tối đa được phép kéo dài khóa học là bao lâu?"),
    ("hỏi lại", "Điểm chuẩn kỹ thuật ô tô năm 2025?"),
    ("hỏi lại", "Học phí ngành khoa học máy tính?"),
    ("hỏi lại", "Chỉ tiêu năm nay là bao nhiêu?"),
    ("câu mẫu", "xin chào"),
    ("câu mẫu", "cảm ơn bạn nhé"),
    ("câu mẫu", "Thời tiết Hà Nội hôm nay thế nào?"),
    ("câu mẫu", "Điểm chuẩn ngành Y đa khoa Đại học Y Hà Nội?"),
]
Send = Callable[[str], Awaitable[tuple[int, int, AsyncIterator[str] | None]]]


def _feed(line: str, current: list[str]) -> tuple[str, dict] | None:
    """Mot dong SSE: 'event: x' nho ten su kien; 'data: {...}' tra (ten, du lieu)."""
    if line.startswith("event:"):
        current[0] = line[6:].strip()
    elif line.startswith("data:"):
        return current[0], json.loads(line[5:].strip() or "{}")
    return None


def parse_sse(lines: list[str]) -> list[tuple[str, dict]]:
    current, out = [""], []
    for ln in lines:
        if ev := _feed(ln, current):
            out.append(ev)
    return out


def timing(events: list[tuple[float, str, dict]]) -> dict:
    """events: (giay ke tu luc gui, ten, du lieu). TTFT = token dau tien, khong co thi = final."""
    tokens = [t for t, name, _ in events if name == "token"]
    final = next(t for t, name, _ in events if name == "final")
    return {"ttft": tokens[0] if tokens else final, "total": final, "stream": bool(tokens)}


def percentile(xs: list[float], p: float) -> float:
    """Hang gan nhat (nearest-rank): P95 cua 20 mau = mau thu 19."""
    s = sorted(xs)
    return s[max(0, -(-p * len(s) // 100) - 1)] if s else 0.0


async def measure(send: Send, question: str, *, clock: Callable[[], float] = time.perf_counter,
                  sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> dict:
    """Gui mot cau, do TTFT / ca luot. 429 -> cho Retry-After roi gui lai; dong ho bat dau lai tu lan gui thanh cong."""
    while True:
        t0 = clock()
        status, retry_after, lines = await send(question)
        if status == 429:
            await sleep(max(1, retry_after))
            continue
        if status != 200 or lines is None:
            return {"error": f"HTTP {status}"}
        current, events = [""], []
        async for ln in lines:
            if ev := _feed(ln, current):
                events.append((clock() - t0, *ev))
        names = [e[1] for e in events]
        if "final" not in names:
            return {"error": "không có sự kiện final" + (" (có error)" if "error" in names else "")}
        final = next(d for _, n, d in events if n == "final")
        return {**timing(events), "error_code": (final.get("metadata") or {}).get("error_code")}


async def run(url: str) -> list[dict]:
    import httpx

    async with httpx.AsyncClient(base_url=url, timeout=90) as client:
        try:
            (await client.get("/api/health")).raise_for_status()
        except httpx.HTTPError as e:
            raise SystemExit(f"Không gọi được server {url} ({e}). Chạy: python backend/run.py") from e

        async def send(question: str):
            req = client.build_request("POST", "/api/chat/stream",
                                       json={"thread_id": str(uuid.uuid4()), "message": question})
            resp = await client.send(req, stream=True)
            if resp.status_code != 200:
                retry = int(resp.headers.get("Retry-After", "1") or 1)
                await resp.aclose()
                return resp.status_code, retry, None

            async def lines():
                try:
                    async for ln in resp.aiter_lines():
                        yield ln
                finally:
                    await resp.aclose()
            return 200, 0, lines()

        await measure(send, WARMUP)
        out = []
        for flow, q in QUESTIONS:
            out.append({"luong": flow, "cau": q, **await measure(send, q)})
        return out


def report(rows: list[dict], url: str, today: str) -> str:
    ok = [r for r in rows if "error" not in r]
    lines = [f"# Đo độ trễ qua API — {today}", "",
             (f"Sinh bởi `scripts/eval_latency.py` (PLAN - Dot 2 buoc C, C3). Server `{url}` — **máy local, chỉ "
              "tham khảo** (PRD 22.1 đo trên môi trường deploy thử nghiệm). Tuần tự, mỗi câu một hội thoại mới, bỏ 1 "
              "câu khởi động, không tính thời gian chờ 429."), "",
             "| Luồng | Số câu | TTFT P50 | TTFT P95 | Cả lượt P50 | Cả lượt P95 |", "|---|--:|--:|--:|--:|--:|"]
    for flow in [*dict.fromkeys(r["luong"] for r in ok), "tất cả"]:
        xs = ok if flow == "tất cả" else [r for r in ok if r["luong"] == flow]
        tt, tot = [r["ttft"] for r in xs], [r["total"] for r in xs]
        lines.append(f"| {flow} | {len(xs)} | {percentile(tt, 50):.2f} s | {percentile(tt, 95):.2f} s | "
                     f"{percentile(tot, 50):.2f} s | {percentile(tot, 95):.2f} s |")
    tt_all = [r["ttft"] for r in ok]
    lines += ["", (f"**PRD 22.1:** TTFT P50 < 2 s → {percentile(tt_all, 50):.2f} s · P95 < 4 s → "
                   f"{percentile(tt_all, 95):.2f} s"), "",
              "| Luồng | Câu | TTFT | Cả lượt | Stream | Lỗi |", "|---|---|--:|--:|---|---|"]
    for r in rows:
        if "error" in r:
            lines.append(f"| {r['luong']} | {r['cau']} | — | — | — | {r['error']} |")
        else:
            lines.append(f"| {r['luong']} | {r['cau']} | {r['ttft']:.2f} s | {r['total']:.2f} s | "
                         f"{'có' if r['stream'] else 'không'} | {r.get('error_code') or ''} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    a = ap.parse_args()
    rows = asyncio.run(run(a.url))
    now = datetime.now().astimezone()
    out = ROOT / "docs" / "ghi_chu" / f"{now:%Y-%m-%d} - Do do tre.md"
    out.write_text(report(rows, a.url, f"{now:%Y-%m-%d}"), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"{len(rows)} câu, {sum('error' in r for r in rows)} lỗi -> {out}")


if __name__ == "__main__":
    main()
