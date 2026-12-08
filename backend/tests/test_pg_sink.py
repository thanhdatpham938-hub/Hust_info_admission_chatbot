"""Sink log Postgres (PLAN - Dot 2 buoc E luu log Postgres (v1)). Can Postgres dang chay (marker db), khong OpenAI."""

import uuid

import pytest
from app.observability.pg_sink import open_log_sink

pytestmark = pytest.mark.db


def row(tid, question="Điểm IT1 [SĐT]?"):
    return {"thread_id": tid, "question": question, "answer": "29,19", "intent": "ADMISSION_QUERY",
            "fallback_reason": None, "error_code": None, "language": "vi", "used_template": False, "rewrites": 1,
            "cancelled": False, "ttft_ms": 3400, "total_ms": 5200, "stage_ms": {"routing": 2400},
            "tokens_in": 11800, "tokens_cached": 9300, "tokens_out": 400, "cost_usd": 0.0012,
            "prompt_version": "abc123", "trace": {"tools": [{"tool": "admission_scores"}]}}


async def fetch(sink, tid):
    async with sink.pool.connection() as con:
        cur = await con.execute("SELECT * FROM app.turn_logs WHERE thread_id = %s", (tid,))
        return await cur.fetchall()


async def cleanup(sink, tid):
    async with sink.pool.connection() as con:
        await con.execute("DELETE FROM app.turn_logs WHERE thread_id = %s", (tid,))


async def test_mo_hai_lan_khong_loi_ghi_roi_doc_lai_du_cot():
    tid = f"test-{uuid.uuid4()}"
    await (await open_log_sink(dataset_version="2026.1")).close()      # lan 1: tao bang
    sink = await open_log_sink(dataset_version="2026.1")                # lan 2: bang da co
    try:
        await sink.write(row(tid))
        got = await fetch(sink, tid)
        assert len(got) == 1
        r = got[0]
        assert (r["question"], r["rewrites"], r["dataset_version"], r["cancelled"]) == ("Điểm IT1 [SĐT]?", 1,
                                                                                       "2026.1", False)
        assert r["stage_ms"] == {"routing": 2400} and r["trace"]["tools"][0]["tool"] == "admission_scores"
        assert float(r["cost_usd"]) == pytest.approx(0.0012) and r["created_at"] is not None
    finally:
        await cleanup(sink, tid)
        await sink.close()


async def test_don_ban_ghi_qua_han_giu_ban_moi():
    old, new = f"test-{uuid.uuid4()}", f"test-{uuid.uuid4()}"
    sink = await open_log_sink()
    try:
        await sink.write(row(old))
        await sink.write(row(new))
        async with sink.pool.connection() as con:
            await con.execute("UPDATE app.turn_logs SET created_at = now() - interval '40 days' WHERE thread_id = %s",
                              (old,))
        await sink.purge(30)
        assert await fetch(sink, old) == [] and len(await fetch(sink, new)) == 1
    finally:
        await cleanup(sink, new)
        await sink.close()


async def test_tong_chi_phi_va_so_luot_tu_moc_cho_tran_ngay():
    """PLAN Dot 3 buoc B: mo lai server giua ngay doc so da tieu. Bang co the co log that -> so theo do chenh."""
    from datetime import UTC, datetime, timedelta
    since = datetime.now(UTC) - timedelta(hours=1)
    a, b, old = (f"test-{uuid.uuid4()}" for _ in range(3))
    sink = await open_log_sink()
    try:
        before = await sink.totals_since(since)
        await sink.write(row(a))
        await sink.write({**row(b), "cost_usd": None})                  # model chua co gia: van tinh mot luot
        await sink.write(row(old))
        async with sink.pool.connection() as con:
            await con.execute("UPDATE app.turn_logs SET created_at = now() - interval '2 hours' WHERE thread_id = %s",
                              (old,))
        spent, turns = await sink.totals_since(since)
        assert spent - before[0] == pytest.approx(0.0012) and turns - before[1] == 2
    finally:
        for t in (a, b, old):
            await cleanup(sink, t)
        await sink.close()


# ---------------------------------------------------------------- mo sink an toan (khong can DB cho 2 ca dau)
@pytest.mark.parametrize("enabled,url,want", [
    (False, None, "off"),
    (True, "postgresql://khong:co@127.0.0.1:1/khong", "error"),      # khong mo duoc -> server van chay, khong ghi
])
async def test_mo_sink_loi_hoac_tat_thi_none(enabled, url, want):
    from app.observability.pg_sink import open_sink_or_none
    sink, state = await open_sink_or_none(enabled, url=url, timeout=1)
    assert sink is None and state == want


async def test_mo_sink_duoc_thi_ok():
    from app.observability.pg_sink import open_sink_or_none
    sink, state = await open_sink_or_none(True)
    try:
        assert state == "ok" and sink is not None
    finally:
        if sink is not None:                                 # review: khong de AttributeError che loi that
            await sink.close()


async def test_dau_cuoi_run_turn_ghi_mot_dong_da_che():
    from app.graph.run import run_turn
    from test_graph_flow import T1, ro
    from test_run_turn import drain, make_graph
    tid = f"test-{uuid.uuid4()}"
    q = "Điểm IT1 2025? sđt em 0912345678"
    sink = await open_log_sink()
    try:
        g = make_graph({q: ro(calls=[T1(["IT1"], [2025])])})
        events = [e async for e in run_turn(g, tid, q, None, sink=sink)]
        await drain()
        got = await fetch(sink, tid)
        assert events[-1]["event"] == "final" and len(got) == 1
        assert "0912345678" not in got[0]["question"] and "[SĐT]" in got[0]["question"]
        assert got[0]["intent"] == "ADMISSION_QUERY" and got[0]["trace"]["tools"][0]["tool"] == "admission_scores"
    finally:
        await cleanup(sink, tid)
        await sink.close()


async def test_xoa_log_cua_mot_hoi_thoai_giu_so_tien_cho_tran_ngay():
    """B08 (anh chot Q5): xoa hoi thoai thi xoa NOI DUNG log (cau hoi, cau tra loi, vet, ma hoi thoai); log hoi thoai
    khac giu nguyen. Review dot 3: GIU dong so tien / so luot — xoa han dong thi khoi dong lai server, tran ngay doc
    totals_since thieu -> ne duoc tran bang cach xoa hoi thoai."""
    from datetime import UTC, datetime, timedelta
    since = datetime.now(UTC) - timedelta(hours=1)
    gone, kept = f"test-{uuid.uuid4()}", f"test-{uuid.uuid4()}"
    sink = await open_log_sink()
    marker = f"bi mat {uuid.uuid4()}"
    try:
        await sink.write(row(gone, question=marker))
        await sink.write(row(gone, question=marker))
        await sink.write(row(kept))
        before = await sink.totals_since(since)
        assert await sink.delete_thread(gone) == 2
        assert await fetch(sink, gone) == [] and len(await fetch(sink, kept)) == 1
        async with sink.pool.connection() as con:
            cur = await con.execute("SELECT count(*) AS n FROM app.turn_logs WHERE question = %s OR trace::text LIKE %s",
                                    (marker, f"%{marker}%"))
            assert (await cur.fetchone())["n"] == 0                       # noi dung da mat
        assert await sink.totals_since(since) == before                    # so tien / so luot con nguyen
    finally:
        await cleanup(sink, kept)
        async with sink.pool.connection() as con:                          # dong da xoa noi dung cua test
            await con.execute("DELETE FROM app.turn_logs WHERE thread_id = '' AND prompt_version = 'abc123' "
                              "AND created_at > now() - interval '1 hour'")
        await sink.close()


async def test_runtime_xoa_hoi_thoai_xoa_ca_checkpoint_lan_log():
    """B08 dau cuoi tren Postgres that: Runtime.delete_thread (API goi) xoa checkpoint (langgraph) + log (app)."""
    from contextlib import AsyncExitStack

    from app.graph.checkpoint import close_checkpointer, open_checkpointer
    from app.runtime import Runtime
    from langgraph.checkpoint.base import empty_checkpoint
    tid = str(uuid.uuid4())
    saver, sink = await open_checkpointer(), await open_log_sink()
    ids = []
    try:
        await saver.aput({"configurable": {"thread_id": tid, "checkpoint_ns": ""}}, empty_checkpoint(), {}, {})
        await sink.write(row(tid))
        ids = [r["id"] for r in await fetch(sink, tid)]
        rt = Runtime(graph=None, saver=saver, qdrant=None, stack=AsyncExitStack(), sink=sink)
        await rt.delete_thread(tid)
        assert await saver.aget_tuple({"configurable": {"thread_id": tid}}) is None
        assert await fetch(sink, tid) == []
    finally:
        # Dong da bi xoa noi dung (thread_id = '') -> don theo id, khong theo tid (dot 4: truoc day sot 1 dong/lan chay)
        async with sink.pool.connection() as con:
            await con.execute("DELETE FROM app.turn_logs WHERE id = ANY(%s)", (ids,))
        await sink.close()
        await close_checkpointer(saver)


# ================================================================ 👍👎 + gop y (PLAN Dot 4 buoc C)
async def feedback_of(sink, turn_id):
    async with sink.pool.connection() as con:
        cur = await con.execute("SELECT * FROM app.feedback WHERE turn_id = %s", (turn_id,))
        return await cur.fetchall()


async def drop_feedback(sink, thread_id):
    async with sink.pool.connection() as con:
        await con.execute("DELETE FROM app.feedback WHERE thread_id = %s", (thread_id,))


async def test_ban_ghi_log_luu_ma_luot():
    tid, turn = f"test-{uuid.uuid4()}", str(uuid.uuid4())
    sink = await open_log_sink()
    try:
        await sink.write({**row(tid), "turn_id": turn})
        assert str((await fetch(sink, tid))[0]["turn_id"]) == turn
    finally:
        await cleanup(sink, tid)
        await sink.close()


async def test_gop_y_gui_lai_thi_ghi_de_va_che_noi_dung():
    tid, turn = f"test-{uuid.uuid4()}", str(uuid.uuid4())
    sink = await open_log_sink()
    try:
        await sink.write_feedback(thread_id=tid, turn_id=turn, rating="up", reason=None, comment=None)
        await sink.write_feedback(thread_id=tid, turn_id=turn, rating="down", reason="sai_thong_tin",
                                  comment="sai rồi, gọi em 0912345678")
        got = await feedback_of(sink, turn)
        assert len(got) == 1 and (got[0]["rating"], got[0]["reason"]) == ("down", "sai_thong_tin")
        assert "0912345678" not in got[0]["comment"] and "[SĐT]" in got[0]["comment"]
    finally:
        await drop_feedback(sink, tid)
        await sink.close()


async def test_don_gop_y_qua_han_cung_voi_log():
    old, new = f"test-{uuid.uuid4()}", f"test-{uuid.uuid4()}"
    t_old, t_new = str(uuid.uuid4()), str(uuid.uuid4())
    sink = await open_log_sink()
    try:
        await sink.write_feedback(thread_id=old, turn_id=t_old, rating="down", reason=None, comment=None)
        await sink.write_feedback(thread_id=new, turn_id=t_new, rating="up", reason=None, comment=None)
        async with sink.pool.connection() as con:
            await con.execute("UPDATE app.feedback SET updated_at = now() - interval '40 days' WHERE turn_id = %s",
                              (t_old,))
        await sink.purge(30)
        assert await feedback_of(sink, t_old) == [] and len(await feedback_of(sink, t_new)) == 1
    finally:
        await drop_feedback(sink, new)
        await sink.close()


async def test_xoa_hoi_thoai_xoa_han_gop_y_cua_no():
    """Anh chot Q6 dot 4: gop y khong co so tien can giu -> xoa han dong."""
    gone, kept = f"test-{uuid.uuid4()}", f"test-{uuid.uuid4()}"
    t_gone, t_kept = str(uuid.uuid4()), str(uuid.uuid4())
    sink = await open_log_sink()
    try:
        await sink.write_feedback(thread_id=gone, turn_id=t_gone, rating="down", reason="khac", comment="x")
        await sink.write_feedback(thread_id=kept, turn_id=t_kept, rating="up", reason=None, comment=None)
        await sink.delete_thread(gone)
        assert await feedback_of(sink, t_gone) == [] and len(await feedback_of(sink, t_kept)) == 1
    finally:
        await drop_feedback(sink, kept)
        await sink.close()


async def test_gop_y_toi_sau_khi_hoi_thoai_da_xoa_thi_khong_luu():
    """Review dot 4: tab khac / goi dang bay toi SAU delete_thread -> khong duoc luu lai gop y (cam ket B08)."""
    tid, turn = f"test-{uuid.uuid4()}", str(uuid.uuid4())
    sink = await open_log_sink()
    ids = []
    try:
        await sink.write({**row(tid), "turn_id": turn})
        ids = [r["id"] for r in await fetch(sink, tid)]
        await sink.delete_thread(tid)
        await sink.write_feedback(thread_id=tid, turn_id=turn, rating="down", reason="khac", comment="bi mat")
        assert await feedback_of(sink, turn) == []
    finally:
        await drop_feedback(sink, tid)
        async with sink.pool.connection() as con:
            await con.execute("DELETE FROM app.turn_logs WHERE id = ANY(%s)", (ids,))
        await sink.close()
