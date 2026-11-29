"""Cham cau tra loi theo tung chang tu file vet (PLAN - Sua loi P0 (v1), buoc 1). KHONG goi OpenAI.

Dung: python scripts/eval_score.py data/cache/traces/<ngay>_<gio>.jsonl [--out FILE.md]
      vet do scripts/eval_synth.py ghi; dap an la cac cot moi cua backend/tests/eval/synth_cases.csv.

Cham theo thu tu, bao chang DAU TIEN sai (sai som thi chang sau khong con y nghia):
  router     tool_ky_vong khong nam trong cac lenh goi
  tool       tool ky vong tra error / invalid
  retrieval  khong doan nao trong doan_dung duoc lay ve
  answer     thieu mot nhom phai_co, hoac co cum khong_duoc_co
Cot trong = bo qua chang do. So chuoi khong phan biet hoa thuong, GIU dau (normalize() bien "29,39" thanh "29 39").
May cham chi la loc tho: so chuoi khong hieu nghia, ca dat van co the sai -> giu cot cham_tay.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "backend" / "tests" / "eval" / "synth_cases.csv"
KEY_COLUMNS = ("tool_ky_vong", "doan_dung", "phai_co", "khong_duoc_co")


def _alts(cell: str) -> list[str]:
    return [x.strip() for x in (cell or "").split("|") if x.strip()]


def score_case(case: dict, trace: dict) -> dict:
    """{chang_sai: None | router | tool | retrieval | answer | loi_chay, chi_tiet, verify_bat_duoc, dat}."""
    def out(stage, detail=""):
        caught = any(step for step in trace.get("verify_log") or [])
        return {"chang_sai": stage, "chi_tiet": detail, "verify_bat_duoc": caught, "dat": stage is None}

    if trace.get("error"):
        return out("loi_chay", trace["error"])
    tools = trace.get("tools") or []
    called = {t["tool"] for t in tools}
    want = [t.strip() for t in (case.get("tool_ky_vong") or "").split(";") if t.strip()]
    if miss := [t for t in want if t not in called]:
        return out("router", f"không gọi {', '.join(miss)} (gọi: {', '.join(sorted(called)) or '—'})")
    if bad := [t["tool"] for t in tools if t["tool"] in want and t.get("status") in ("error", "invalid")]:
        return out("tool", f"{', '.join(bad)} lỗi")
    if doan := _alts(case.get("doan_dung")):
        got = {c.get("chunk_id") for step in trace.get("retrieval") or [] for c in step}
        if not got & set(doan):
            return out("retrieval", f"không lấy về {' hoặc '.join(doan)}")
    answer = (trace.get("answer") or "").casefold()
    for group in (case.get("phai_co") or "").split(";;"):
        alts = _alts(group)
        if alts and not any(a.casefold() in answer for a in alts):
            return out("answer", f"thiếu: {' | '.join(alts)}")
    if hit := [a for a in _alts(case.get("khong_duoc_co")) if a.casefold() in answer]:
        return out("answer", f"có cụm sai: {hit[0]}")
    return out(None)


def keyed_cases() -> dict[str, dict]:
    rows = csv.DictReader(CASES.open(encoding="utf-8-sig"))
    return {r["id"]: r for r in rows if any((r.get(k) or "").strip() for k in KEY_COLUMNS)}


def report(results: list[tuple[dict, dict]]) -> str:
    stages = ["router", "tool", "retrieval", "answer", "loi_chay"]
    lines = [f"# Chấm theo chặng — {len(results)} ca có đáp án", "",
             "| Đạt | " + " | ".join(f"Sai ở {s}" for s in stages) + " |", "|---" * (len(stages) + 1) + "|",
             f"| {sum(r['dat'] for _, r in results)} | "
             + " | ".join(str(sum(r["chang_sai"] == s for _, r in results)) for s in stages) + " |", "",
             "| Ca | Chặng sai | Chi tiết | verify đã bắt | Chấm tay | Duyệt |", "|---|---|---|---|---|---|"]
    for case, r in results:
        lines.append(f"| {case['id']} | {r['chang_sai'] or 'đạt'} | {r['chi_tiet']} | "
                     f"{'có' if r['verify_bat_duoc'] else ''} | {case.get('cham_tay') or ''} | "
                     f"{'✓' if (case.get('duyet') or '').strip() else 'chưa'} |")
    lines += ["", "Máy chấm chỉ so chuỗi: ca \"đạt\" vẫn có thể sai nghĩa, xem cột Chấm tay."]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("traces", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    cases = keyed_cases()
    traces = [json.loads(ln) for ln in a.traces.read_text(encoding="utf-8").splitlines() if ln.strip()]
    results = [(cases[t["id"]], score_case(cases[t["id"]], t)) for t in traces if t.get("id") in cases]
    text = report(results)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
