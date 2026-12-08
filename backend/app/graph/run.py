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
import uuid
from collections.abc import AsyncIterator, Callable
from typing import Protocol

from app.core.usage import cost_usd, usage_scope
from app.observability.turn_log import build_log_row, prompt_version

log = logging.getLogger(__name__)


def response_of(state: dict) -> dict:
    """Phan state tra ra ngoai (PRD 19 + clarification cho nut bam Tuan 5). Khong co `draft` (co cua node `answer`
    tam truoc Synthesizer) va khong lo state noi bo."""
    t = state["turn"]
    return {"answer": t.get("answer", ""), "citations": t.get("citations") or [],
            "clarification": t.get("clarification"),
            "suggestions": t.get("suggestions") or [],           # cau goi y (PLAN Dot 4 buoc B)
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


def _log_in_background(sink: Sink, state: dict, marks: dict, usage: list, thread_id: str,
                       error_code: str | None = None, turn_id: str | None = None) -> None:
    """Tao ban ghi + ghi o nen. MOI loi (ca luc tao ban ghi) chi canh bao: log hong khong duoc lam mat cau tra loi
    da xong, cung khong duoc thay CancelledError / GeneratorExit dang lan ra (review 2026-12-04)."""
    try:
        row = {**build_log_row(state, marks, usage, thread_id, prompt_version()), "turn_id": turn_id}
        if error_code and not row.get("error_code"):
            row = {**row, "error_code": error_code, "cancelled": False}
        task = asyncio.create_task(_safe_write(sink, row))
    except Exception as e:                       # noqa: BLE001
        log.warning("Tao ban ghi log loi (thread %s): %s", thread_id[:8], e)
        return
    _pending.add(task)
    task.add_done_callback(_pending.discard)


async def flush_pending(timeout: float = 5.0) -> None:
    """Cho cac ban ghi dang ghi o nen xong truoc khi dong sink (Runtime.close) — khong mat luot cuoi khi tat server."""
    if _pending:
        await asyncio.wait(set(_pending), timeout=timeout)


def _report_cost(on_cost: Callable[[float | None], None], usage: list) -> None:
    """Bao chi phi luot cho tran ngay (PLAN Dot 3 buoc B). Loi o day chi canh bao, khong lam hong cau tra loi."""
    try:
        on_cost(cost_usd(usage))
    except Exception as e:                       # noqa: BLE001
        log.warning("Bao chi phi luot loi: %s", e)


async def run_turn(graph, thread_id: str, question: str, choice: str | None = None,
                   sink: Sink | None = None,
                   on_cost: Callable[[float | None], None] | None = None) -> AsyncIterator[dict]:
    """durability="exit": chi ghi checkpoint khi graph ket thuc (mac dinh ghi sau MOI buoc, ~9 lan/luot o A8). Luot bi
    huy (het gio, dong trang) khong ghi gi. Luot LOI van ghi state luc loi: cau hoi treo do start_turn bo o luot sau.

    sink (PLAN - Dot 2 buoc D): moi luot MOT ban ghi (build_log_row: da che, co token / chi phi / moc thoi gian), ghi O
    NEN — loi hay cham khong anh huong cau tra loi. Ban ghi tao TRUOC khi phat `final` (nguoi dung dong trang ngay sau
    van con); luot khong toi `final` (dong trang, loi) ghi o finally, danh dau bi huy (anh chot Q2 2026-12-04).

    on_cost (PLAN - Dot 3 buoc B): goi DUNG MOT LAN moi luot voi chi phi USD (None = model chua co gia), ca luot loi /
    bi huy — da goi OpenAI la da tieu tien. Goi TRUOC `final` khi luot xong, de luot ke tiep thay so moi."""
    state, logged, failed, t0 = None, False, None, time.perf_counter()
    # Ma luot cho 👍👎 (PLAN Dot 4 buoc C): UUID (khong doan duoc, co truoc khi log ghi xong o nen). CHI khi co log:
    # log tat -> None -> frontend an nut 👍👎 (anh chot Q2 = b 2026-12-08)
    turn_id = str(uuid.uuid4()) if sink is not None else None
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
            if on_cost is not None:
                _report_cost(on_cost, list(usage))
                on_cost = None                   # da bao: finally khong bao lan hai
            if sink is not None:
                _log_in_background(sink, state or {}, marks, list(usage), thread_id, turn_id=turn_id)
                logged = True
            yield {"event": "final", "data": {**response_of(state), "turn_id": turn_id}}
        except Exception:
            failed = "INTERNAL_ERROR"            # loi trong graph: ghi la LOI, khong phai nguoi dung bo di (review)
            raise
        finally:
            if on_cost is not None:              # luot khong toi `final` (loi, dong trang, het gio)
                _report_cost(on_cost, list(usage))
            if sink is not None and not logged:
                # Khong toi `final`: dong trang / het gio (GeneratorExit tu with_deadline) -> bi huy; loi -> error_code
                marks.pop("final", None)
                partial = state or {"turn": {"question": question}}
                _log_in_background(sink, partial, marks, list(usage), thread_id, failed, turn_id)
