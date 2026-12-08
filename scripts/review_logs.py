"""Doc log tung luot tu Postgres app.turn_logs (PLAN - Dot 2 buoc E luu log Postgres (v1)). KHONG goi OpenAI.

  python scripts/review_logs.py [--since 7]                    so tong N ngay gan nhat
  python scripts/review_logs.py --export-cases FILE.csv        luot dang xem -> ca danh gia nhap (cot nhu synth_cases,
                                                               cot duyet trong) de anh duyet roi chep vao bo do

Ban ghi da che thong tin ca nhan tu buoc D; script khong in `trace` tho ra man hinh.
"""

import argparse
import asyncio
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts")]
from eval_latency import percentile

CASE_COLUMNS = ("id", "group", "source", "question", "tool_ky_vong", "doan_dung", "phai_co", "khong_duoc_co",
                "nguon_dap_an", "cham_tay", "duyet")
# Luot dang xem (anh chot Q2 2026-12-04): khong co du lieu / do tin cay thap / bi xep lac de (lo cau chao bi sot, cau
# hop le bi tu choi nham). Cau chao binh thuong bo qua.
WORTH_REASONS = {"not_found", "low_confidence", "off_topic"}


def summarize(rows: list[dict], tz=None) -> dict:
    """tz: mui gio de nhom chi phi theo ngay (None = gio may)."""
    ttft = [r["ttft_ms"] for r in rows if r.get("ttft_ms") is not None]
    total = [r["total_ms"] for r in rows if r.get("total_ms") is not None and not r.get("cancelled")]
    cost: dict[str, float] = defaultdict(float)
    for r in rows:
        cost[r["created_at"].astimezone(tz).date().isoformat()] += float(r.get("cost_usd") or 0)
    return {
        "n": len(rows),
        "by_reason": Counter(r.get("fallback_reason") or ("bị huỷ" if r.get("cancelled") else "trả lời") for r in rows),
        "errors": sum(1 for r in rows if r.get("error_code")),
        "cancelled": sum(1 for r in rows if r.get("cancelled")),
        "rewrites": sum(1 for r in rows if (r.get("rewrites") or 0) >= 1),
        "templates": sum(1 for r in rows if r.get("used_template")),
        "crisis": sum(1 for r in rows if r.get("crisis")),       # PLAN Dot 3 buoc C: co khoi ho tro
        # 👍👎 (PLAN Dot 4 buoc C): noi bang app.feedback theo turn_id
        "thumbs_up": sum(1 for r in rows if r.get("rating") == "up"),
        "thumbs_down": sum(1 for r in rows if r.get("rating") == "down"),
        "down_reasons": Counter(r.get("reason") or "không chọn" for r in rows if r.get("rating") == "down"),
        "ttft_p50": percentile(ttft, 50), "ttft_p95": percentile(ttft, 95),
        "total_p50": percentile(total, 50), "total_p95": percentile(total, 95),
        "cost_by_day": {d: round(c, 6) for d, c in sorted(cost.items())},
    }


def pick_cases(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r.get("error_code") or r.get("cancelled") or (r.get("rewrites") or 0) >= 1
            or r.get("used_template") or r.get("fallback_reason") in WORTH_REASONS
            or r.get("rating") == "down"]                       # nguoi dung bam 👎: ca dang dua vao bo do nhat


def _down(r: dict) -> str | None:
    """"👎 ly_do: gop y" (gop y da che khi luu)."""
    if r.get("rating") != "down":
        return None
    return f"👎 {r.get('reason') or 'không chọn'}" + (f": {r['comment']}" if r.get("comment") else "")


def to_case_rows(rows: list[dict], day: str) -> list[dict]:
    out = []
    for i, r in enumerate(rows, 1):
        why = [x for x in (r.get("fallback_reason"), r.get("error_code"),
                           "bị huỷ" if r.get("cancelled") else None,
                           f"viết lại {r['rewrites']}" if (r.get("rewrites") or 0) >= 1 else None,
                           "bản dựng từ dữ liệu" if r.get("used_template") else None,
                           _down(r)) if x]
        out.append({c: "" for c in CASE_COLUMNS} | {
            # Ma theo id dong log (review 2026-12-04): xuat hai lan trong ngay khong trung ma
            "id": f"L{day.replace('-', '')}-{r['id'] if r.get('id') is not None else f'{i:02d}'}",
            "group": "log", "source": f"log_{day}",
            "question": r["question"], "nguon_dap_an": "log: " + "; ".join(why)})
    return out


async def fetch(days: int) -> list[dict]:
    from app.observability.pg_sink import open_log_sink
    sink = await open_log_sink()
    try:
        async with sink.pool.connection() as con:
            cur = await con.execute("SELECT t.id, t.created_at, t.question, t.answer, t.intent, t.fallback_reason, "
                                    "t.error_code, t.used_template, t.rewrites, t.cancelled, t.ttft_ms, t.total_ms, "
                                    "t.cost_usd, coalesce((t.trace->>'crisis')::boolean, false) AS crisis, "
                                    "f.rating, f.reason, f.comment "
                                    "FROM app.turn_logs t LEFT JOIN app.feedback f ON f.turn_id = t.turn_id "
                                    "WHERE t.created_at >= now() - make_interval(days => %s) "
                                    "ORDER BY t.created_at", (days,))
            return await cur.fetchall()
    finally:
        await sink.close()


def print_summary(s: dict, days: int) -> None:
    print(f"# Log {days} ngày gần nhất — {s['n']} lượt")
    if not s["n"]:
        return
    pct = lambda k: f"{s[k]} ({100 * s[k] / s['n']:.0f}%)"
    print(f"Lỗi: {pct('errors')} · bị huỷ: {pct('cancelled')} · viết lại: {pct('rewrites')} · "
          f"bản dựng từ dữ liệu: {pct('templates')} · có khối hỗ trợ khủng hoảng: {pct('crisis')}")
    print(f"TTFT P50 {s['ttft_p50']} ms · P95 {s['ttft_p95']} ms · cả lượt P50 {s['total_p50']} ms · "
          f"P95 {s['total_p95']} ms")
    print("Theo kết quả: " + ", ".join(f"{k} {v}" for k, v in s["by_reason"].most_common()))
    reasons = ", ".join(f"{k} {v}" for k, v in s["down_reasons"].most_common())
    print(f"Góp ý: 👍 {s['thumbs_up']} · 👎 {s['thumbs_down']}" + (f" ({reasons})" if reasons else ""))
    print("Chi phí theo ngày (USD): " + ", ".join(f"{d} {c:.4f}" for d, c in s["cost_by_day"].items()))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=int, default=7, help="so ngay gan nhat")
    ap.add_argument("--export-cases", type=Path, help="ghi luot dang xem thanh ca nhap (CSV cot synth_cases)")
    a = ap.parse_args()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    sys.stdout.reconfigure(encoding="utf-8")
    rows = asyncio.run(fetch(a.since))
    print_summary(summarize(rows), a.since)
    if a.export_cases:
        from datetime import date
        cases = to_case_rows(pick_cases(rows), date.today().isoformat())   # noqa: DTZ011 — ngay may, nhu eval_*
        with a.export_cases.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CASE_COLUMNS, lineterminator="\r\n")
            w.writeheader()
            w.writerows(cases)
        print(f"{len(cases)} ca nháp -> {a.export_cases} (cột duyet trống: anh duyệt rồi chép vào bộ đo)")


if __name__ == "__main__":
    main()
