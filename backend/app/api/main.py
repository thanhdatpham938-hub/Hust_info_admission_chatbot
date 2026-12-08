"""FastAPI (PLAN - API (v1)). Seam 2: create_app(runtime_factory, settings).

Lop mong: kiem body, goi run_turn() (app/graph/run.py), doi su kien thanh JSON / SSE. Moi quy tac tra loi nam
trong graph. Runtime (pool, ToolContext, checkpointer, graph) mo mot lan trong lifespan; test truyen Runtime gia.
"""

import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse

from app.api.budget import DailyBudget
from app.api.limits import RateLimiter, ThreadLocks, client_ip
from app.api.schemas import ChatRequest, ChatResponse, ErrorBody, FeedbackRequest
from app.core.config import Settings, get_settings
from app.graph import templates as T
from app.graph.run import run_turn

log = logging.getLogger(__name__)
RuntimeFactory = Callable[[], Awaitable[Any]]
# Loi ngoai graph chua biet ngon ngu nguoi hoi -> in ca hai ban (templates.render "other")
INTERNAL_ANSWER = T.render("internal_error", "other")
DAILY_LIMIT_ANSWER = T.render("daily_limit", "other")


def error(status: int, code: str, message: str, answer: str | None = None,
          headers: dict[str, str] | None = None) -> JSONResponse:
    body = ErrorBody(error_code=code, message=message, answer=answer).model_dump(exclude_none=True)
    return JSONResponse(body, status_code=status, headers=headers)


async def with_deadline(agen: AsyncIterator, seconds: float) -> AsyncIterator:
    """Gioi han CA luot (Q7). Chi boc timeout quanh tung lan cho phan tu ke tiep, KHONG boc qua `yield`: neu boc qua
    yield, het gio luc ben nhan dang ban (Starlette dang send) se huy task o ngoai generator -> CancelledError khong
    duoc doi thanh TimeoutError, luong SSE dut khong co error/done (review 2026-11-27)."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + seconds
    try:
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                raise TimeoutError
            try:
                async with asyncio.timeout(remaining):
                    x = await anext(agen)
            except StopAsyncIteration:
                return
            yield x
    finally:
        await agen.aclose()


def sse_line(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def internal_error() -> JSONResponse:
    return error(500, "INTERNAL_ERROR", "Lỗi hệ thống", INTERNAL_ANSWER)


def create_app(runtime_factory: RuntimeFactory, settings: Settings | None = None,
               clock: Callable[[], float] = time.monotonic, budget: DailyBudget | None = None) -> FastAPI:
    """`clock`: test truyen dong ho gia de kiem cua so 60 s. `budget`: test truyen tran ngay co dong ho gia."""
    s = settings or get_settings()
    limiter = RateLimiter(s.rate_limit_per_min, clock)
    delete_limiter = RateLimiter(s.delete_rate_limit_per_min, clock)
    feedback_limiter = RateLimiter(s.feedback_rate_limit_per_min, clock)
    locks = ThreadLocks(s.turn_timeout_s + 10, clock)
    budget = budget or DailyBudget(s.daily_cost_cap_usd, s.daily_turn_cap)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.runtime = await runtime_factory()
        # Mo lai server giua ngay: cong so da tieu hom nay tu turn_logs (Runtime gia / log tat -> khong co, bat dau 0)
        if (spent_since := getattr(app.state.runtime, "spent_since", None)) is not None:
            try:
                budget.seed(*await spent_since(budget.start_of_day()))
            except Exception as e:                         # noqa: BLE001 — khong doc duoc thi bat dau tu 0
                log.warning("Khong doc duoc chi phi hom nay cho tran ngay: %s", e)
        try:
            yield
        finally:
            await app.state.runtime.close()

    app = FastAPI(title="HUST Info & Admission Assistant", lifespan=lifespan)
    app.state.settings = s
    # Frontend khac cong/ten mien -> trinh duyet chan neu khong khai bao. Chi GET, POST; khong cookie.
    # expose_headers: khac origin thi trinh duyet giau moi header tru vai header co ban -> frontend khong doc duoc
    # Retry-After cua 429 (code-review frontend 2026-11-28)
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()],
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"], expose_headers=["Retry-After"])

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(x) for x in first.get("loc", ())[1:]) or "body"
        return error(422, "INVALID_REQUEST", f"{where}: {first.get('msg', 'dữ liệu không hợp lệ')}")

    def refuse(request: Request, tid: str) -> JSONResponse | None:
        """Kiem truoc khi chay luot (va truoc khi mo luong SSE). Khong tu choi thi thread DA bi khoa: noi goi phai
        release. IP sau proxy: TRUSTED_PROXY_HOPS (B09) — khong tin phan X-Forwarded-For do client tu viet.
        Tran ngay kiem TRUOC (PLAN Dot 3 buoc B): het tran thi khong ai chay duoc, khong can dem theo IP."""
        if not budget.allow():
            return error(503, "DAILY_LIMIT", "Hệ thống đã hết lượt trả lời hôm nay.", DAILY_LIMIT_ANSWER)
        return too_fast(request) or busy(tid)

    def too_fast(request: Request, lim: RateLimiter = limiter, what: str = "câu") -> JSONResponse | None:
        peer = request.client.host if request.client else "?"
        # Moi dong X-Forwarded-For (proxy co the THEM dong moi thay vi noi): .get() chi tra dong dau = client viet
        xff = ",".join(request.headers.getlist("x-forwarded-for")) or None
        wait = lim.hit(client_ip(peer, xff, s.trusted_proxy_hops))
        if wait is not None:
            return error(429, "RATE_LIMITED", f"Bạn gửi quá {lim.per_min} {what} mỗi phút, thử lại sau {wait} giây.",
                         headers={"Retry-After": str(wait)})
        return None

    def busy(tid: str) -> JSONResponse | None:
        """Khong tu choi thi thread DA bi khoa: noi goi phai release."""
        if not locks.acquire(tid):
            return error(409, "THREAD_BUSY", "Câu trước trong cuộc trò chuyện này chưa trả lời xong.")
        return None

    def events(request: Request, tid: str, req: ChatRequest) -> AsyncIterator[dict]:
        """run_turn() co gioi han ca luot (Q7: 60 s). Loi/qua gio -> nem ra de route doi thanh 500 / su kien error."""
        rt = request.app.state.runtime
        # sink (PLAN Dot 2 buoc D): Runtime that gan o buoc E (Postgres); Runtime gia / chua bat -> None, khong ghi
        return with_deadline(run_turn(rt.graph, tid, req.message, req.choice, sink=getattr(rt, "sink", None),
                                      on_cost=budget.add), s.turn_timeout_s)

    @app.post("/api/chat", response_model=ChatResponse)
    async def chat(req: ChatRequest, request: Request):
        tid = str(req.thread_id or uuid.uuid4())
        if (no := refuse(request, tid)) is not None:
            return no
        try:
            final = [ev async for ev in events(request, tid, req) if ev["event"] == "final"][-1]["data"]
        except Exception:                                  # log day du, nguoi dung chi thay cau mau
            log.exception("Luot hoi loi ngoai graph (thread %s)", tid[:8])
            return internal_error()
        finally:
            locks.release(tid)
        return {"thread_id": tid, **final}

    @app.post("/api/chat/stream")
    async def chat_stream(req: ChatRequest, request: Request):
        """SSE (muc 4.2): meta -> status/token/replace... -> final -> done. Loi sau khi da mo luong -> error -> done.
        Nguoi dung dong trang thi Starlette huy generator: luot dang chay bi huy, khong ghi checkpoint (run_turn dung
        durability="exit"); cau hoi treo neu co do start_turn bo o luot sau."""
        tid = str(req.thread_id or uuid.uuid4())
        if (no := refuse(request, tid)) is not None:
            return no

        async def body() -> AsyncIterator[str]:
            try:
                yield sse_line("meta", {"thread_id": tid})
                try:
                    async for ev in events(request, tid, req):
                        data = ev["data"]
                        if ev["event"] == "final":
                            data = ChatResponse.model_validate({"thread_id": tid, **data}).model_dump(mode="json")
                        yield sse_line(ev["event"], data)
                except Exception:                          # log day du, nguoi dung chi thay cau mau
                    log.exception("Luot hoi loi ngoai graph (thread %s, stream)", tid[:8])
                    yield sse_line("error", ErrorBody(error_code="INTERNAL_ERROR", message="Lỗi hệ thống",
                                                      answer=INTERNAL_ANSWER).model_dump())
                yield sse_line("done", {})
            finally:                                       # ca khi nguoi dung dong trang (generator bi huy)
                locks.release(tid)

        # X-Accel-Buffering: proxy (nginx/Render) khong gom luong lai roi moi gui
        return StreamingResponse(body(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.delete("/api/threads/{thread_id}", status_code=204)
    async def delete_thread(thread_id: uuid.UUID, request: Request):
        """B08 (PLAN Dot 3 buoc D): xoa hoi thoai O MAY CHU — checkpoint + log cua thread (anh chot Q5). Khong can dang
        nhap: thread_id la UUID ngau nhien chi trinh duyet nguoi dung biet. Thread khong co cung 204 (khong lo thread nao
        ton tai). Dang tra loi -> 409: luot do se ghi checkpoint lai ngay sau khi xoa. Tinh vao gioi han tan suat, KHONG
        tinh vao tran ngay (xoa khong ton tien; het tran van phai xoa duoc)."""
        tid = str(thread_id)
        if (no := too_fast(request, delete_limiter, "lần xoá") or busy(tid)) is not None:
            return no
        try:
            await request.app.state.runtime.delete_thread(tid)
        except Exception:
            log.exception("Xoa hoi thoai loi (thread %s)", tid[:8])
            return internal_error()
        finally:
            locks.release(tid)
        return Response(status_code=204)

    @app.post("/api/feedback", status_code=204)
    async def feedback(req: FeedbackRequest, request: Request):
        """👍👎 + gop y (PLAN Dot 4 buoc C). Gioi han tan suat RIENG, KHONG tinh tran ngay (khong goi OpenAI). Khong kiem
        turn_id co trong log: ban ghi log ghi o nen, co the chua xong; UUID khong doan duoc + gioi han do dai/tan suat.
        Log tat (khong co sink) -> 503 FEEDBACK_OFF: frontend da an nut khi turn_id null (anh chot Q2 = b)."""
        if (no := too_fast(request, feedback_limiter, "góp ý")) is not None:
            return no
        sink = getattr(request.app.state.runtime, "sink", None)
        if sink is None:
            return error(503, "FEEDBACK_OFF", "Máy chủ đang tắt ghi log nên chưa nhận góp ý.")
        try:
            await sink.write_feedback(thread_id=str(req.thread_id), turn_id=str(req.turn_id), rating=req.rating,
                                      reason=req.reason, comment=req.comment)
        except Exception:
            log.exception("Ghi gop y loi (thread %s)", str(req.thread_id)[:8])
            return internal_error()
        return Response(status_code=204)

    @app.get("/api/health")
    async def health(request: Request) -> JSONResponse:
        """Kiem Postgres, Qdrant, checkpointer (Runtime.health). KHONG goi OpenAI (Q8): bi goi dinh ky, ton tien va
        cham; thieu key thi luot chat da tu tra LLM_ERROR. Khong tinh vao gioi han tan suat."""
        parts = await request.app.state.runtime.health()
        # turn_log chi de bao (PLAN Dot 2 buoc E): log hong khong lam health 503 — frontend se bao mat ket noi sai
        ok = all(v == "ok" for k, v in parts.items() if k not in ("dataset_version", "turn_log"))
        # Tran ngay: chi bao con / het, khong lo so tien ra ngoai (so chi tiet: scripts/review_logs.py)
        return JSONResponse({"status": "ok" if ok else "error", **parts,
                             "budget": "ok" if budget.allow() else "exhausted"}, status_code=200 if ok else 503)

    return app
