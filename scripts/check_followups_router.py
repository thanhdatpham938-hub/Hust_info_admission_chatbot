"""Cau goi y theo ngu canh -> Router xep dung tool? (PLAN - Dot 4 Trai nghiem, muc 3.5, Q7 anh dong y 2026-12-08).

Chay moi cau goi y (vi + en, nganh IT1) trong app/graph/followups.py qua Router THAT (goi OpenAI, TON TIEN: ~0,001 USD
moi cau, 18 cau, < 0,02 USD). Chi chay khi nguoi dung cho phep, 1 lan. Cau "HONG" = Router khong goi tool ky vong:
bam the do se dan toi cau tra loi sai cho -> sua loi cau goi y (khong sua prompt Router).

Dung: python scripts/check_followups_router.py
"""

import asyncio
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts")]
import build_db
from app.core.llm import get_llm
from app.core.usage import cost_usd, usage_scope
from app.graph import followups as F
from app.graph.router import RouterError, calls_as_dicts, route
from app.graph.state import empty_context
from app.tools.context import ToolContext

EXPECT = {id(F.FEE): "tuition_fees", id(F.COMBO): "program_info", id(F.QUOTA): "program_info",
          id(F.SCORE): "admission_scores", id(F.IELTS): "certificate_lookup", id(F.CERT[1]): "admission_scores"}


def cases() -> list[tuple[str, str]]:
    """(cau, tool ky vong), khong trung."""
    out: dict[str, str] = {}
    for q in (F.FEE, F.COMBO, F.QUOTA, F.SCORE, *F.CERT):
        for lang in ("vi", "en"):
            out[q[lang].format(p="IT1")] = EXPECT[id(q)]
    for qs in F.RAG_BY_TOPIC.values():
        for q in qs:
            for lang in ("vi", "en"):
                out[q[lang]] = "rag_search"
    return list(out.items())


async def main_async() -> None:
    rows = cases()
    print(f"{len(rows)} câu gợi ý chạy qua Router thật")
    ctx = ToolContext.from_tables(build_db.build_rows())
    client, today = get_llm(), date.today()          # noqa: DTZ011 (ngay may, nhu eval_router)
    verdict = Counter()
    with usage_scope() as usage:
        for q, expect in rows:
            try:
                out = await route(q, empty_context(), today=today, client=client, tctx=ctx)
            except RouterError as e:
                verdict["llm_error"] += 1
                print(f"{q} | LỖI {str(e)[:80]}")
                continue
            tools = [c["tool"] for c in calls_as_dicts(out)]
            v = "đúng" if expect in tools else "HỎNG"
            verdict[v] += 1
            print(f"{q} | kỳ vọng {expect} | {out.intent} | tool {tools or '-'} | {v}")
        print(dict(verdict), f"| chi phí ≈ {cost_usd(list(usage)) or 0:.4f} USD")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main_async())
