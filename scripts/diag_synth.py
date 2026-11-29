"""Thi nghiem tim goc B03 (PLAN - Sua loi P0 (v1), muc 7). TON PHI THAT: ~45 lan goi Synthesizer (~0,025 USD).
BAO TRUOC va HOI nguoi dung truoc khi chay.

Lay bang chung tu file vet cua eval_synth.py (khong goi lai Router, tool, embedding). Moi ca chay 3 cau hinh x N lan:
  A  chi doan dung (cot doan_dung cua synth_cases.csv)
  B  bang chung that nhu luc do
  C  nhu B + mot loi nhac CHUNG: doi chieu gia dinh cua cau hoi voi van ban (khong nhac rieng tung ca)
Khong sua prompt that. Chi cham ban NHAP dau (khong qua verify): B03 la loi o khau sinh cau.

Dung: python scripts/diag_synth.py data/cache/traces/<file>.jsonl [--cases S12,S18,S31] [--n 5]
      -> data/cache/diag_synth_<ngay>.json (moi cau tra loi) + in tom tat
"""

import argparse
import asyncio
import copy
import csv
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts")]
from app.core.config import get_settings  # noqa: E402
from app.core.llm import get_llm  # noqa: E402
from app.graph.synthesizer import (  # noqa: E402
    SYNTH_MAX_TOKENS,
    SYNTH_TEMPERATURE,
    build_messages,
)

CASES = ROOT / "backend" / "tests" / "eval" / "synth_cases.csv"
PRICE_IN, PRICE_CACHED, PRICE_OUT = 0.15, 0.075, 0.60          # USD / 1M token, gpt-4o-mini (nhu eval_synth.py)
REMINDER_C = ("Trước khi viết: xác định các giả định mà câu hỏi đặt ra (về tiêu chí, đối tượng, thời điểm) và đối "
              "chiếu từng giả định với đúng câu chữ trong đoạn văn bản. Nếu văn bản quy định khác hoặc không nhắc "
              "tới, nói rõ điều đó ở câu ĐẦU, rồi trả lời theo đúng văn bản: giữ nguyên điều kiện, nêu đủ các "
              "trường hợp liên quan.")


def only_right_chunk(payload: dict, trace: dict, right: set[str]) -> dict:
    """Cau hinh A: giu dung doan trong `right`. Doan trong payload chi co id nguon [n] va rank; chunk_id nam o
    trace.retrieval theo cung thu tu rank."""
    ids = [c["chunk_id"] for c in trace["retrieval"][0]]
    keep_ranks = {i + 1 for i, cid in enumerate(ids) if cid in right}
    p = copy.deepcopy(payload)
    kept_n = set()
    for item in p["evidence"]:
        if item.get("chunks"):
            item["chunks"] = [c for c in item["chunks"] if c["rank"] in keep_ranks]
            kept_n |= {str(c["id"]) for c in item["chunks"]}
    p["sources"] = {k: v for k, v in p["sources"].items() if k in kept_n}
    return p


async def one(client, model, payload, extra):
    msgs = build_messages(payload) + ([{"role": "user", "content": extra}] if extra else [])
    r = await client.chat.completions.create(model=model, temperature=SYNTH_TEMPERATURE, max_tokens=SYNTH_MAX_TOKENS,
                                             messages=msgs)
    u = r.usage
    cached = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
    cost = (PRICE_IN * (u.prompt_tokens - cached) + PRICE_CACHED * cached + PRICE_OUT * u.completion_tokens) / 1e6
    return (r.choices[0].message.content or "").strip(), cost


async def run(trace_file: Path, case_ids: list[str], n: int):
    keys = {r["id"]: r for r in csv.DictReader(CASES.open(encoding="utf-8-sig"))}
    traces = {t["id"]: t for t in map(json.loads, trace_file.read_text(encoding="utf-8").splitlines()) if t.get("id")}
    client, model = get_llm(), get_settings().chat_model
    sem = asyncio.Semaphore(4)
    jobs = []
    for cid in case_ids:
        t = traces[cid]
        payload = t["evidence"]["payload"]
        right = {x.strip() for x in keys[cid]["doan_dung"].split("|") if x.strip()}
        configs = {"A": (only_right_chunk(payload, t, right), None), "B": (payload, None), "C": (payload, REMINDER_C)}
        for name, (p, extra) in configs.items():
            for k in range(n):
                jobs.append((cid, name, k, p, extra))

    async def go(job):
        cid, name, k, p, extra = job
        async with sem:
            try:
                text, cost = await one(client, model, p, extra)
                return {"case": cid, "config": name, "run": k, "answer": text, "cost": cost}
            except Exception as e:                       # noqa: BLE001 — ghi lai, khong dung ca dot
                return {"case": cid, "config": name, "run": k, "error": f"{type(e).__name__}: {e}", "cost": 0.0}
    return await asyncio.gather(*(go(j) for j in jobs)), model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("traces", type=Path)
    ap.add_argument("--cases", default="S12,S18,S31")
    ap.add_argument("--n", type=int, default=5)
    a = ap.parse_args()
    loop = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    res, model = asyncio.run(run(a.traces, a.cases.split(","), a.n), loop_factory=loop)
    out = ROOT / "data" / "cache" / f"diag_synth_{date.today()}.json"
    out.write_text(json.dumps({"model": model, "traces": str(a.traces), "results": res}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    errors = sum(1 for r in res if "error" in r)
    print(f"{len(res)} lần gọi, {errors} lỗi, chi phí ước tính {sum(r['cost'] for r in res):.4f} USD -> {out}")


if __name__ == "__main__":
    main()
