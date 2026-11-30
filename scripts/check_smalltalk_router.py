"""Cau chao lop 1 bo sot -> Router xep vao dau? (PLAN - Tinh nang con thieu (v1), 3.1 "Kiem do phu").

Chay cac ca `lop1=khong` cua backend/tests/eval/smalltalk_cases.csv qua Router THAT (goi OpenAI, TON TIEN:
~0,001 USD moi cau, ~11 cau). Chi chay khi nguoi dung cho phep, 1 lan.

Ket luan theo plan:
  - GENERAL_OFF_TOPIC, khong goi tool -> cau `off_topic` than thien (lop 3): tot
  - UNKNOWN, khong goi tool -> cau `no_tool` ("Minh chua xac dinh duoc..."): tam duoc, dem rieng
  - CLARIFICATION_NEEDED hoac goi tool -> hong
  Moi cau "tot" -> KHONG lam lop 2. Co cau hong / nhieu no_tool -> can nhac lop 2 (them chu de vao prompt Router,
  phai do lai AC3).

Dung: python scripts/check_smalltalk_router.py
"""

import asyncio
import csv
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts")]
import build_db
from app.core.llm import get_llm
from app.graph.prefilter import prefilter
from app.graph.router import RouterError, calls_as_dicts, route
from app.graph.state import empty_context
from app.tools.context import ToolContext

CASES = ROOT / "backend" / "tests" / "eval" / "smalltalk_cases.csv"


def load_cases() -> list[dict]:
    with CASES.open(encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if r["lop1"] == "khong" and r["loai"] != "none"]


async def main_async() -> None:
    rows = load_cases()
    rows = [r for r in rows if prefilter(r["cau"], empty_context()) is None]      # lop 1 bat roi thi khong goi
    print(f"{len(rows)} câu chạy qua Router thật")
    ctx = ToolContext.from_tables(build_db.build_rows())
    client, today = get_llm(), date.today()          # noqa: DTZ011 (ngay may, nhu eval_router)
    verdict = Counter()
    for r in rows:
        try:
            out = await route(r["cau"], empty_context(), today=today, client=client, tctx=ctx)
        except RouterError as e:
            verdict["llm_error"] += 1
            print(f"{r['id']} | {r['cau']} | LỖI {str(e)[:80]}")
            continue
        tools = [c["tool"] for c in calls_as_dicts(out)]
        if tools or out.intent not in ("GENERAL_OFF_TOPIC", "UNKNOWN"):
            v = "HỎNG"
        else:
            v = "tốt (off_topic)" if out.intent == "GENERAL_OFF_TOPIC" else "tạm (no_tool)"
        verdict[v] += 1
        print(f"{r['id']} | {r['cau']} | {out.intent} | tool {tools or '-'} | {v}")
    print(dict(verdict))


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main_async())
