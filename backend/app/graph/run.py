"""Seam 1 cua PLAN - API (v1): chay mot luot va phat luong su kien (muc 3, 4.2, 5).

Ca /api/chat va /api/chat/stream dung chung ham nay: mot cho duy nhat quyet "stream hay dem", nen hai endpoint
khong the tra hai ket qua khac nhau.

Su kien: {"event": ten, "data": dict}
  status   {"step": routing | searching | writing | checking}   node bat dau mot buoc dai
  token    {"text": ...}         chi luot chi dung van ban (T7): chu LLM vua sinh
  replace  {"reason": ...}       ban dang stream bi loai, sap viet lai -> frontend xoa phan chu da hien
  final    response_of(state)    LUON la su kien cuoi, mang ca cau tra loi chot (khac phan da stream: co bang,
                                 khoi Nguon, da xoa [n] sai) -> frontend thay phan da stream bang final.answer
"""

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from typing import Protocol

from app.core.usage import usage_scope
from app.observability.turn_log import build_log_row, prompt_version

log = logging.getLogger(__name__)


def response_of(state: dict) -> dict:
    """Phan state tra ra ngoai (PRD 19 + clarification cho nut bam Tuan 5). Khong co `draft` (co cua node `answer`
    tam truoc Synthesizer) va khong lo state noi bo."""
    t = state["turn"]
    return {"answer": t.get("answer", ""), "citations": t.get("citations") or [],
            "clarification": t.get("clarification"),
            "metadata": {"intent": t.get("intent_final"), "language": t.get("language"),
                         "error_code": t.get("error_code"), "fallback_reason": t.get("fallback_reason"),
                         "used_template": bool(t.get("used_template")), "rewrites": t.get("retry", 0)}}


def config_of(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


class Sink(Protocol):
    async def write(self, row: dict) -> None: ...


_pending: set[asyncio.Task] = set()


def pending_writes() -> int:
    """So ban ghi log dang ghi o nen (test cho xong; server khong can)."""
    return len(_pending)


async def _safe_write(sink: Sink, row: dict) -> None:
    try:
        await sink.write(row)
    except Exception as e:                       # noqa: BLE001 — ghi log hong khong duoc lam hong cau tra loi
        log.warning("Ghi log luot hoi loi (thread %s): %s", row.get("thread_id", "")[:8], e)


def _log_in_background(sink: Sink, row: dict) -> None:
    task = asyncio.create_task(_safe_write(sink, row))
    _pending.add(task)
    task.add_done_callback(_pending.discard)


async def run_turn(graph, thread_id: str, question: str, choice: str | None = None,
                   sink: Sink | None = None) -> AsyncIterator[dict]:
    """durability="exit": chi ghi checkpoint khi graph ket thuc (mac dinh ghi sau MOI buoc, ~9 lan/luot o A8). Luot bi
    huy (het gio, dong trang) khong ghi gi. Luot LOI van ghi state luc loi: cau hoi treo do start_turn bo o luot sau.

    sink (PLAN - Dot 2 buoc D): moi luot MOT ban ghi (build_log_row: da che, co token / chi phi / moc thoi gian), ghi O
    NEN — loi hay cham khong anh huong cau tra loi. Ban ghi tao TRUOC khi phat `final` (nguoi dung dong trang ngay sau
    van con); luot khong toi `final` (dong trang, loi) ghi o finally, danh dau bi huy (anh chot Q2 2026-12-04)."""
    state, logged, t0 = None, False, time.perf_counter()
    marks: dict[str, float] = {"start": 0.0}
    with usage_scope() as usage:
        try:
            async for mode, chunk in graph.astream({"turn": {"question": question, "choice": choice}},
                                                   config=config_of(thread_id), stream_mode=["custom", "values"],
                                                   durability="exit"):
                if mode == "custom":
                    now = time.perf_counter() - t0
                    if chunk["event"] == "status":
                        marks.setdefault(chunk["data"]["step"], now)
                    elif chunk["event"] == "token":
                        marks.setdefault("first_token", now)
                    yield chunk
                else:
                    state = chunk
            marks["final"] = time.perf_counter() - t0
            if sink is not None:
                _log_in_background(sink, build_log_row(state or {}, marks, list(usage), thread_id, prompt_version()))
                logged = True
            yield {"event": "final", "data": response_of(state)}
        finally:
            if sink is not None and not logged:
                marks.pop("final", None)
                partial = state or {"turn": {"question": question}}
                _log_in_background(sink, build_log_row(partial, marks, list(usage), thread_id, prompt_version()))
