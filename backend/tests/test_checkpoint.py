"""Seam 3 cua PLAN - API (v1): checkpointer Postgres (muc 6). Can Postgres dang chay (marker db), khong goi OpenAI.

Gia lap "tat roi bat lai server": mo checkpointer, chay luot hoi lai, DONG, mo checkpointer MOI + graph MOI, luot sau
van biet dang cho chon (di duong tat pick_choice, khong goi Router).
"""

import uuid

import pytest
from app.graph.build import build_graph, chat
from app.graph.checkpoint import close_checkpointer, open_checkpointer
from app.graph.nodes import GraphDeps
from test_graph_flow import ASK, GROUPS, FakeRouter, Tools, ask_script, fake_synth

pytestmark = pytest.mark.db


def graph_with(saver, router, tools):
    return build_graph(GraphDeps(route=router, tools=tools.table(), program_group=GROUPS, synthesize=fake_synth),
                       checkpointer=saver)


async def test_tat_bat_lai_van_nho_cau_dang_cho_chon():
    tid = str(uuid.uuid4())
    saver = await open_checkpointer()
    try:
        r1 = await chat(graph_with(saver, FakeRouter(ask_script()), Tools()), tid, ASK)
        assert r1["metadata"]["intent"] == "CLARIFICATION_NEEDED"
    finally:
        await close_checkpointer(saver)

    saver = await open_checkpointer()                       # "server bat lai": pool moi, graph moi
    try:
        router, tools = FakeRouter(ask_script()), Tools()
        r2 = await chat(graph_with(saver, router, tools), tid, "TE-E2")
        assert router.seen == [] and tools.last("admission_scores")["programs"] == ["TE-E2"]
        assert r2["metadata"]["intent"] == "ADMISSION_QUERY"
        r3 = await chat(graph_with(saver, router, tools), tid, ASK)     # them luot tren cung pool (prepare_threshold)
        assert r3["metadata"]["intent"] == "CLARIFICATION_NEEDED" and len(router.seen) == 1
    finally:
        await saver.adelete_thread(tid)
        await close_checkpointer(saver)


# ================================================================ B08 don hoi thoai khong dung (PLAN - Dot 3 buoc D)
async def _put(saver, tid: str, days_ago: int) -> None:
    """Mot checkpoint gia co thoi diem `days_ago` ngay truoc (bang checkpoint khong co cot thoi gian: dung `ts`)."""
    from datetime import UTC, datetime, timedelta

    from langgraph.checkpoint.base import empty_checkpoint
    cp = empty_checkpoint()
    cp["ts"] = (datetime.now(UTC) - timedelta(days=days_ago)).isoformat()
    await saver.aput({"configurable": {"thread_id": tid, "checkpoint_ns": ""}}, cp, {}, {})


async def _has(saver, tid: str) -> bool:
    return await saver.aget_tuple({"configurable": {"thread_id": tid}}) is not None


async def test_don_hoi_thoai_lau_khong_dung_giu_hoi_thoai_moi():
    from app.graph.checkpoint import purge_threads
    saver = await open_checkpointer()
    old, mixed, new = (f"test-{uuid.uuid4()}" for _ in range(3))
    try:
        await _put(saver, old, 40)
        await _put(saver, mixed, 40)
        await _put(saver, mixed, 2)            # hoi thoai cu nhung moi hoi tiep -> tinh theo checkpoint MOI NHAT
        await _put(saver, new, 1)
        n = await purge_threads(saver, 30)
        assert n >= 1
        assert not await _has(saver, old) and await _has(saver, mixed) and await _has(saver, new)
    finally:
        for t in (old, mixed, new):
            await saver.adelete_thread(t)
        await close_checkpointer(saver)
