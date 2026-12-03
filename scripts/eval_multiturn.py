"""Do hoi thoai nhieu luot — AC6 (PLAN - Dot 2 buoc C do dau cuoi (v1), C1).

Chay backend/tests/eval/multiturn_cases.csv qua graph THAT (Router + 7 tool + Synthesizer, nhu eval_synth.py), moi hoi
thoai mot thread_id, cac luot gui tuan tu. Cham moi luot bang score_turn(): dung tool, dung tham so (nam: sau merge;
nganh / phuong thuc: MA tool da nhan dang), cau tra loi du y (eval_score.score_case).

TON PHI THAT (goi OpenAI): ~0,03 USD cho 24 luot. HOI nguoi dung truoc khi chay; chay 1 lan.
Can: docker compose up -d (Postgres + Qdrant), OPENAI_API_KEY trong .env.

Dung: python scripts/eval_multiturn.py
      -> docs/ghi_chu/<ngay> - Do nhieu luot.md
      -> data/cache/traces/<ngay>_<gio>_multiturn.jsonl  (vet tung luot, cham lai mien phi)
"""

import asyncio
import csv
import json
import sys
import uuid
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts")]
from app.graph.trace import trace_of
from eval_score import score_case

CASES = ROOT / "backend" / "tests" / "eval" / "multiturn_cases.csv"
TRACES = ROOT / "data" / "cache" / "traces"
CONCURRENCY = 4                       # so hoi thoai chay song song; cac luot trong mot hoi thoai luon tuan tu
ENTITY_OF = {"programs": "program", "methods": "method"}     # tham so so qua MA da nhan dang (resolved)


def parse_params(spec: str) -> dict[str, set[str]]:
    """'programs=IT1+IT2;years=2025' -> {'programs': {'IT1','IT2'}, 'years': {'2025'}}; 'years=' -> phai trong."""
    out = {}
    for part in (spec or "").split(";"):
        if "=" in part:
            key, val = part.split("=", 1)
            out[key.strip()] = {v.strip() for v in val.split("+") if v.strip()}
    return out


def _actual(call: dict, key: str) -> set[str]:
    if key in ENTITY_OF:
        return {c for r in call.get("resolved") or [] if r["entity_type"] == ENTITY_OF[key] for c in r["codes"]}
    val = (call.get("args") or {}).get(key)
    vals = val if isinstance(val, list) else ([] if val in (None, "") else [val])
    return {str(v) for v in vals}


def score_turn(row: dict, trace: dict) -> dict:
    """{dat, loi}: dung tool ('-' = khong duoc goi tool), dung tham so, cau tra loi du y."""
    loi = []
    tools = trace.get("tools") or []
    want = (row.get("tool_ky_vong") or "").strip()
    if want == "-":
        if tools:
            loi.append(f"không được gọi tool (gọi: {', '.join(t['tool'] for t in tools)})")
    elif want and not any(t["tool"] == want for t in tools):
        loi.append(f"tool: cần {want} (gọi: {', '.join(t['tool'] for t in tools) or '—'})")
    elif want:
        call = next(t for t in tools if t["tool"] == want)
        for key, expected in parse_params(row.get("tham_so_ky_vong")).items():
            got = _actual(call, key)
            if got != expected:
                loi.append(f"{key}: cần {sorted(expected) or 'trống'} (có {sorted(got) or 'trống'})")
    answer = score_case({"phai_co": row.get("phai_co"), "khong_duoc_co": row.get("khong_duoc_co")}, trace)
    if not answer["dat"]:
        loi.append(answer["chi_tiet"])
    return {"dat": not loi, "loi": loi}


def load_conversations() -> dict[str, list[dict]]:
    with CASES.open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["duyet"].strip()]
    conv: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        conv[r["hoi_thoai"]].append(r)
    return {k: sorted(v, key=lambda r: int(r["luot"])) for k, v in sorted(conv.items())}


async def run() -> tuple[list[dict], list[dict]]:
    from app.core.llm import get_llm
    from app.db.pool import close_pool, open_pool
    from app.graph.build import chat
    from app.tools.context import ToolContext
    from eval_synth import Usage, build_eval_graph

    await open_pool()
    try:
        ctx = await ToolContext.load()
        client = Usage(get_llm())
        graph = build_eval_graph(client, ctx)
        sem = asyncio.Semaphore(CONCURRENCY)

        async def one(turns: list[dict]) -> list[dict]:
            out, tid = [], str(uuid.uuid4())
            async with sem:
                for row in turns:
                    try:
                        r = await chat(graph, tid, row["cau"])
                    except Exception as e:                       # noqa: BLE001 — ghi lai, khong dung ca dot do
                        out.append({**row, "dat": False, "loi": [f"lỗi chạy: {type(e).__name__}: {e}"],
                                    "trace": {"error": str(e)}, "llm_error": False})
                        continue
                    t = {"hoi_thoai": row["hoi_thoai"], "luot": row["luot"], **trace_of(r["_state"]["turn"])}
                    out.append({**row, **score_turn(row, t), "trace": t,
                                "llm_error": r["metadata"]["error_code"] == "LLM_ERROR"})
            return out

        results = [x for conv in await asyncio.gather(*(one(v) for v in load_conversations().values())) for x in conv]
        return results, client.log
    finally:
        await close_pool()


def report(results: list[dict], log: list[dict], today: str) -> str:
    from eval_synth import cost
    ok = sum(r["dat"] for r in results)
    errors = sum(r["llm_error"] for r in results)
    lines = [f"# Đo hội thoại nhiều lượt (AC6) — {today}", "",
             "Sinh bởi `scripts/eval_multiturn.py` (PLAN - Dot 2 buoc C, C1). Graph thật, chạy **1 lần**.", "",
             (f"**AC6: {ok}/{len(results)} lượt đạt** (ngưỡng đề xuất 90%) · lỗi LLM: {errors} · "
              f"chi phí ước tính {cost(log):.3f} USD"), "",
             "| Hội thoại | Lượt | Câu | Đạt | Lỗi |", "|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['hoi_thoai']} | {r['luot']} | {r['cau']} | {'✓' if r['dat'] else '✗'} | "
                     f"{'; '.join(r['loi'])} |")
    if errors:
        lines += ["", f"⚠️ {errors} lượt lỗi LLM: số AC6 chưa tin được, chạy lại các lượt đó."]
    return "\n".join(lines) + "\n"


def main() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    results, log = asyncio.run(run())
    now = datetime.now().astimezone()
    out = ROOT / "docs" / "ghi_chu" / f"{now:%Y-%m-%d} - Do nhieu luot.md"
    out.write_text(report(results, log, f"{now:%Y-%m-%d}"), encoding="utf-8")
    TRACES.mkdir(parents=True, exist_ok=True)
    traces = TRACES / f"{now:%Y-%m-%d_%H%M}_multiturn.jsonl"
    traces.write_text("".join(json.dumps(r["trace"], ensure_ascii=False, default=str) + "\n" for r in results),
                      encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"AC6 {sum(r['dat'] for r in results)}/{len(results)} -> {out}\nVết -> {traces}")


if __name__ == "__main__":
    main()
