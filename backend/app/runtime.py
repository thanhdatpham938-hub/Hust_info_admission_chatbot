"""Runtime that cua server (PLAN - API (v1) muc 3, 7): mo MOT lan trong lifespan FastAPI, dong khi tat.

Gom: pool chi doc `hust` (tool), ToolContext (nap du lieu mot lan), checkpointer Postgres (pool ghi, schema
langgraph), Retriever T7 (Qdrant), graph that (Router + Synthesizer goi OpenAI). Test API dung Runtime gia cung giao
dien: `graph`, `health()`, `close()`.

Tai nguyen dong bang AsyncExitStack (review 2026-11-27): buoc nao loi khi mo thi dong nguoc nhung cai da mo; khi tat,
mot cai dong loi khong lam bo sot cac cai con lai.
"""

import asyncio
import contextlib
import logging
from collections.abc import Awaitable, Callable
from contextlib import AsyncExitStack

from qdrant_client import AsyncQdrantClient

from app.core.config import get_settings
from app.db.pool import close_pool, fetch_one, open_pool
from app.graph.build import build_graph
from app.graph.checkpoint import (
    close_checkpointer,
    open_checkpointer,
    ping,
    purge_threads,
)
from app.graph.nodes import GraphDeps
from app.graph.router import route
from app.graph.run import flush_pending
from app.observability.pg_sink import PgLogSink, open_sink_or_none
from app.tools.context import ToolContext
from app.tools.rag_tool import close_retriever

log = logging.getLogger(__name__)
PURGE_EVERY_S = 24 * 3600          # don log (Dot 2 buoc E) + hoi thoai (Dot 3 buoc D) qua han moi ngay


async def _dataset_version() -> str | None:
    """Chi de gan vao log; doc loi khong duoc chan server khoi dong (review 2026-12-04)."""
    try:
        return (await fetch_one("SELECT dataset_version FROM build_info LIMIT 1") or {}).get("dataset_version")
    except Exception as e:                                 # noqa: BLE001
        log.warning("Khong doc duoc dataset_version cho log: %s", e)
        return None


async def _stop(task: asyncio.Task) -> None:
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


async def _purge_daily(what: str, job: Callable[[], Awaitable[int]]) -> None:
    """Don ngay khi mo roi moi 24 gio; loi chi canh bao (don la viec phu, khong duoc lam sap server)."""
    while True:
        try:
            n = await job()
            if n:
                log.info("Da xoa %d %s qua han", n, what)
        except Exception as e:                             # noqa: BLE001
            log.warning("Don %s loi: %s", what, e)
        await asyncio.sleep(PURGE_EVERY_S)


class Runtime:
    def __init__(self, graph, saver, qdrant: AsyncQdrantClient, stack: AsyncExitStack,
                 sink: PgLogSink | None = None, sink_state: str = "off") -> None:
        self.graph, self.saver, self.qdrant, self._stack = graph, saver, qdrant, stack
        self.sink, self._sink_state = sink, sink_state         # run_turn(..., sink=runtime.sink) qua API (buoc D/E)

    @classmethod
    async def open(cls) -> "Runtime":
        s = get_settings()
        async with AsyncExitStack() as stack:
            await open_pool()
            stack.push_async_callback(close_pool)
            stack.push_async_callback(close_retriever)          # Retriever T7 tao luoi o luot dau, dong khi tat
            ctx = await ToolContext.load()
            saver = await open_checkpointer()
            stack.push_async_callback(close_checkpointer, saver)
            # B08: hoi thoai khong dung qua N ngay tu xoa (anh chot 30) — chay ca khi log tat
            threads = asyncio.create_task(_purge_daily("hoi thoai", lambda: purge_threads(saver, s.thread_retention_days)))
            stack.push_async_callback(_stop, threads)
            # Client Qdrant RIENG cho /api/health: Retriever tao kem AsyncOpenAI, thieu OPENAI_API_KEY thi nem loi ->
            # health bao nham Qdrant hong (Q8: health khong phu thuoc OpenAI)
            qdrant = AsyncQdrantClient(url=s.qdrant_url.replace("localhost", "127.0.0.1"), timeout=5)
            stack.push_async_callback(qdrant.close)

            async def tool_ctx() -> ToolContext:
                return ctx

            # synthesize=None -> Synthesizer that (app.graph.synthesizer.generate, co stream)
            graph = build_graph(GraphDeps(route=route, tool_ctx=tool_ctx, program_group=ctx.program_group,
                                          program_names=ctx.program_names), checkpointer=saver)
            # Log tung luot (PLAN Dot 2 buoc E): mo loi / tat -> sink None, server van chay
            version = await _dataset_version() if s.turn_log_enabled else None
            sink, sink_state = await open_sink_or_none(s.turn_log_enabled, dataset_version=version)
            if sink is not None:
                stack.push_async_callback(sink.close)
                stack.push_async_callback(flush_pending)          # chay TRUOC sink.close (LIFO): khong mat luot cuoi
                purge = asyncio.create_task(_purge_daily("ban ghi log va gop y", lambda: sink.purge(s.turn_log_retention_days)))
                stack.push_async_callback(_stop, purge)
            return cls(graph, saver, qdrant, stack.pop_all(), sink, sink_state)   # chuyen quyen dong cho Runtime.close

    async def delete_thread(self, thread_id: str) -> None:
        """B08 (PLAN Dot 3 buoc D): nguoi dung xoa hoi thoai -> xoa checkpoint VA log cua no (anh chot Q5). Loi thi
        nem ra: API tra 500, frontend bao "chua xoa duoc tren may chu" (don tu dong sau 30 ngay la luoi an toan)."""
        await self.saver.adelete_thread(thread_id)
        if self.sink is not None:
            # Ban ghi log ghi O NEN, khoa thread nha truoc khi INSERT xong (review dot 3): cho cac ban ghi dang ghi
            # xong roi moi xoa, neu khong luot vua xong / vua bi huy van nam lai trong log
            await flush_pending()
            await self.sink.delete_thread(thread_id)

    async def spent_since(self, since) -> tuple[float, int]:
        """(USD, so luot) tu `since` cho tran ngay khi mo server (PLAN Dot 3 buoc B). Log tat -> (0, 0): tran ngay
        bat dau tu 0 sau moi lan khoi dong lai (ghi o .env.example)."""
        if self.sink is None:
            return 0.0, 0
        return await self.sink.totals_since(since)

    async def health(self) -> dict:
        """Tung phan "ok" / "error"; khong goi OpenAI (Q8)."""
        out, version = {}, None
        try:
            row = await fetch_one("SELECT dataset_version FROM build_info LIMIT 1")
            version = row["dataset_version"] if row else None
            out["postgres"] = "ok"
        except Exception as e:                             # noqa: BLE001 — health bao loi, khong nem
            log.warning("health postgres: %s", e)
            out["postgres"] = "error"
        try:
            ok = await self.qdrant.collection_exists(get_settings().qdrant_collection)
            out["qdrant"] = "ok" if ok else "error"
        except Exception as e:                             # noqa: BLE001
            log.warning("health qdrant: %s", e)
            out["qdrant"] = "error"
        try:
            await ping(self.saver)
            out["checkpointer"] = "ok"
        except Exception as e:                             # noqa: BLE001
            log.warning("health checkpointer: %s", e)
            out["checkpointer"] = "error"
        # turn_log chi de bao: API khong tinh vao trang thai chung (log hong khong lam health 503)
        if self.sink is None:
            out["turn_log"] = self._sink_state
        else:
            try:
                await self.sink.ping()
                out["turn_log"] = "ok"
            except Exception as e:                             # noqa: BLE001
                log.warning("health turn_log: %s", e)
                out["turn_log"] = "error"
        return {**out, "dataset_version": version}

    async def close(self) -> None:
        await self._stack.aclose()
