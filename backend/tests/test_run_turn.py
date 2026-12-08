"""Seam 1 cua PLAN - API (v1): run_turn() phat luong su kien cua mot luot (muc 4.2, 5).

Router gia + tool gia + Synthesizer gia + InMemorySaver: khong goi OpenAI, khong can Postgres/Qdrant.
"""

import json
import uuid

import pytest
from app.graph.build import build_graph
from app.graph.nodes import GraphDeps
from app.graph.run import run_turn
from test_graph_flow import GROUPS, T1, T7, FakeRouter, Tools, fake_synth, ro


class StreamingSynth:
    """Synthesizer gia biet stream: tra lan luot cac ban trong `drafts`, moi tu goi on_token mot lan."""

    def __init__(self, *drafts):
        self.drafts, self.calls = list(drafts), 0

    async def __call__(self, payload, issues, on_token=None):
        chunk_id = payload["evidence"][0]["chunks"][0]["id"]
        text = self.drafts[min(self.calls, len(self.drafts) - 1)].format(id=chunk_id)
        self.calls += 1
        if on_token:
            for i, word in enumerate(text.split(" ")):
                on_token(word if i == 0 else " " + word)
        return text


QUY_CHE = {"Điều kiện cảnh báo học tập?": ro(intent="REGULATION_QUERY", calls=[T7("cảnh báo học tập")])}


def make_graph(script, synth=fake_synth):
    router, tools = FakeRouter(script), Tools()
    return build_graph(GraphDeps(route=router, tools=tools.table(), program_group=GROUPS, synthesize=synth))


async def collect(graph, question, choice=None, thread_id=None):
    return [e async for e in run_turn(graph, thread_id or str(uuid.uuid4()), question, choice)]


def names(events):
    return [e["event"] for e in events]


async def test_luot_so_lieu_chi_bao_tien_do_roi_gui_ca_cau():
    g = make_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    events = await collect(g, "Điểm IT1 2025?")
    assert names(events) == ["status", "status", "status", "status", "final"]
    assert [e["data"]["step"] for e in events[:-1]] == ["routing", "searching", "writing", "checking"]
    final = events[-1]["data"]
    assert final["answer"].startswith("Kết quả tra cứu admission_scores.")
    assert final["metadata"]["intent"] == "ADMISSION_QUERY"
    assert "_state" not in final and "draft" not in final["metadata"]


async def test_luot_chi_van_ban_stream_tung_chu_roi_gui_cau_chot():
    g = make_graph(QUY_CHE, StreamingSynth("Sinh viên bị cảnh báo khi điểm thấp [{id}]."))
    events = await collect(g, "Điều kiện cảnh báo học tập?")
    assert names(events)[-1] == "final"
    streamed = "".join(e["data"]["text"] for e in events if e["event"] == "token")
    assert streamed == "Sinh viên bị cảnh báo khi điểm thấp [1]."
    assert names(events).index("token") < names(events).index("final")
    final = events[-1]["data"]["answer"]
    assert final.startswith(streamed) and final != streamed       # cau chot them khoi Nguon do code ghep
    assert "Quy chế đào tạo 2025" in final


async def test_ban_da_stream_bi_verify_loai_thi_bao_xoa_roi_stream_ban_moi():
    synth = StreamingSynth("Quy chế yêu cầu 99 tín chỉ [{id}].",          # so la -> verify loai
                           "Sinh viên bị cảnh báo khi điểm thấp [{id}].")
    g = make_graph(QUY_CHE, synth)
    events = await collect(g, "Điều kiện cảnh báo học tập?")
    seq = [e["event"] for e in events if e["event"] in ("token", "replace", "final")]
    cut = seq.index("replace")
    assert set(seq[:cut]) == {"token"} and seq.count("replace") == 1
    assert set(seq[cut + 1:-1]) == {"token"} and seq[-1] == "final"
    after = "".join(e["data"]["text"] for e in events[[e["event"] for e in events].index("replace"):]
                    if e["event"] == "token")
    assert after == "Sinh viên bị cảnh báo khi điểm thấp [1]."
    final = events[-1]["data"]
    assert "99" not in final["answer"] and final["metadata"]["rewrites"] == 1


async def test_luot_loi_giua_chung_khong_de_lai_cau_hoi_treo_trong_lich_su():
    """Review 2026-11-27: LangGraph luu checkpoint sau MOI buoc. Luot loi/het gio/bi huy giua chung (sau start_turn)
    de lai cau hoi trong `messages` ma khong co cau tra loi -> luot sau Router thay hai cau hoi lien tiep."""
    q1, q2, q3 = "Điểm IT1 2025?", "Điểm IT2 2025?", "Điểm IT1 2024?"
    router = FakeRouter({q1: ro(calls=[T1(["IT1"], [2025])]), q2: ro(calls=[T1(["IT2"], [2025])]),
                         q3: ro(calls=[T1(["IT1"], [2024])])})

    async def synth(payload, issues, on_token=None):
        if "IT2" in json.dumps(payload, ensure_ascii=False):
            raise RuntimeError("loi ngoai du kien")          # khong phai SynthError -> thoat khoi graph
        return await fake_synth(payload, issues)

    g = build_graph(GraphDeps(route=router, tools=Tools().table(), program_group=GROUPS, synthesize=synth))
    tid = str(uuid.uuid4())
    await collect(g, q1, thread_id=tid)
    with pytest.raises(RuntimeError):
        await collect(g, q2, thread_id=tid)
    await collect(g, q3, thread_id=tid)
    history = router.seen[-1]["history"]
    assert [m["content"] for m in history if m["role"] == "user"] == [q1]


# ================================================================ ghi log tung luot (PLAN - Dot 2 buoc D)
class Sink:
    def __init__(self, fail=False, delay=0.0):
        self.rows, self.fail, self.delay = [], fail, delay

    async def write(self, row):
        import asyncio
        await asyncio.sleep(self.delay)
        if self.fail:
            raise RuntimeError("db hong")
        self.rows.append(row)


async def drain():
    """Cho cac task ghi log o nen chay xong."""
    import asyncio

    from app.graph.run import pending_writes
    while pending_writes():
        await asyncio.sleep(0.01)


async def test_moi_luot_mot_ban_ghi_co_thoi_gian():
    sink = Sink()
    g = make_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    events = [e async for e in run_turn(g, str(uuid.uuid4()), "Điểm IT1 2025?", None, sink=sink)]
    await drain()
    assert names(events)[-1] == "final" and len(sink.rows) == 1
    row = sink.rows[0]
    assert row["intent"] == "ADMISSION_QUERY" and not row["cancelled"] and row["total_ms"] is not None
    assert "routing" in row["stage_ms"] and row["trace"]["tools"][0]["tool"] == "admission_scores"


async def test_sink_loi_van_co_final():
    sink = Sink(fail=True)
    g = make_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    events = [e async for e in run_turn(g, str(uuid.uuid4()), "Điểm IT1 2025?", None, sink=sink)]
    await drain()
    assert names(events)[-1] == "final" and sink.rows == []


async def test_sink_cham_khong_lam_cham_final():
    import time
    sink = Sink(delay=1.0)
    g = make_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    t = time.perf_counter()
    events = [e async for e in run_turn(g, str(uuid.uuid4()), "Điểm IT1 2025?", None, sink=sink)]
    assert names(events)[-1] == "final" and time.perf_counter() - t < 0.8
    await drain()
    assert len(sink.rows) == 1


async def test_luot_bi_cong_chan_cung_ghi():
    """Q1 (anh chot 2026-12-04): cau chao khong goi LLM van co ban ghi."""
    sink = Sink()
    g = make_graph({})
    [e async for e in run_turn(g, str(uuid.uuid4()), "xin chào", None, sink=sink)]
    await drain()
    assert len(sink.rows) == 1 and sink.rows[0]["fallback_reason"] == "greeting" and sink.rows[0]["cost_usd"] == 0


async def test_dong_trang_giua_chung_ghi_luot_bi_huy():
    """Q2 (anh chot 2026-12-04): nguoi dung dong trang (generator bi dong truoc final) -> ban ghi cancelled."""
    sink = Sink()
    g = make_graph(QUY_CHE, synth=StreamingSynth("Nội dung quy chế dài [{id}]."))
    agen = run_turn(g, str(uuid.uuid4()), "Điều kiện cảnh báo học tập?", None, sink=sink)
    async for e in agen:
        if e["event"] == "token":
            break
    await agen.aclose()
    await drain()
    assert len(sink.rows) == 1 and sink.rows[0]["cancelled"] and sink.rows[0]["answer"] == ""


async def test_khong_co_sink_khong_ghi():
    g = make_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    events = await collect(g, "Điểm IT1 2025?")
    assert names(events)[-1] == "final"


async def test_tao_ban_ghi_loi_van_co_final(monkeypatch):
    """Review 2026-12-04: build_log_row ném loi (vd vet thieu truong) khong duoc lam mat cau tra loi da xong."""
    import app.graph.run as run_mod

    def boom(*a, **kw):
        raise KeyError("entity_type")
    monkeypatch.setattr(run_mod, "build_log_row", boom)
    sink = Sink()
    g = make_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    events = [e async for e in run_turn(g, str(uuid.uuid4()), "Điểm IT1 2025?", None, sink=sink)]
    assert names(events)[-1] == "final" and sink.rows == []


async def test_tao_ban_ghi_loi_khi_dong_trang_khong_nem_them_loi(monkeypatch):
    import app.graph.run as run_mod

    def boom(*a, **kw):
        raise KeyError("entity_type")
    monkeypatch.setattr(run_mod, "build_log_row", boom)
    g = make_graph(QUY_CHE, synth=StreamingSynth("Nội dung quy chế dài [{id}]."))
    agen = run_turn(g, str(uuid.uuid4()), "Điều kiện cảnh báo học tập?", None, sink=Sink())
    async for e in agen:
        if e["event"] == "token":
            break
    await agen.aclose()                                     # khong duoc nem KeyError ra ngoai


# ================================================================ tran chi phi ngay (PLAN - Dot 3 buoc B)
class PayingRouter(FakeRouter):
    """Router gia goi mot client OpenAI gia DA BOC metered: 100 token vao (80 cache), 10 ra."""

    async def __call__(self, question, ctx, history, today):
        from app.core.usage import metered
        from test_usage import client
        await metered(client()).chat.completions.parse(model="gpt-4o-mini")
        return await super().__call__(question, ctx, history, today)


def paying_graph(script):
    return build_graph(GraphDeps(route=PayingRouter(script), tools=Tools().table(), program_group=GROUPS,
                                 synthesize=fake_synth))


async def test_moi_luot_bao_chi_phi_mot_lan_cho_tran_ngay():
    costs = []
    g = paying_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    events = [e async for e in run_turn(g, str(uuid.uuid4()), "Điểm IT1 2025?", None, on_cost=costs.append)]
    assert names(events)[-1] == "final"
    # gpt-4o-mini: (20 x 0,15 + 80 x 0,075 + 10 x 0,60) / 1e6 = 15e-6 USD
    assert costs == [pytest.approx(15e-6)]


async def test_luot_bi_huy_sau_khi_goi_llm_van_bao_chi_phi_dung_mot_lan():
    costs = []
    g = build_graph(GraphDeps(route=PayingRouter(QUY_CHE), tools=Tools().table(), program_group=GROUPS,
                              synthesize=StreamingSynth("Nội dung quy chế dài [{id}].")))
    agen = run_turn(g, str(uuid.uuid4()), "Điều kiện cảnh báo học tập?", None, on_cost=costs.append)
    async for e in agen:
        if e["event"] == "token":
            break
    await agen.aclose()
    assert costs == [pytest.approx(15e-6)]


async def test_bao_chi_phi_loi_van_co_final():
    def broken(_):
        raise RuntimeError("dem hong")

    g = paying_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    events = [e async for e in run_turn(g, str(uuid.uuid4()), "Điểm IT1 2025?", None, on_cost=broken)]
    assert names(events)[-1] == "final"


# ================================================================ B08 xoa ngay sau luot (review dot 3)
async def test_xoa_hoi_thoai_ngay_sau_luot_khong_sot_ban_ghi_log_dang_ghi():
    """Ban ghi log ghi O NEN; khoa thread nha ngay khi luot xong -> DELETE co the chay truoc INSERT. Runtime phai cho
    cac ban ghi dang ghi xong roi moi xoa, neu khong cau hoi con nam lai trong log sau khi nguoi dung da xoa."""
    from contextlib import AsyncExitStack

    from app.runtime import Runtime

    class SlowSink(Sink):
        async def delete_thread(self, tid):
            self.rows = [r for r in self.rows if r["thread_id"] != tid]

    class Saver:
        async def adelete_thread(self, tid):
            pass

    sink, tid = SlowSink(delay=0.3), str(uuid.uuid4())
    g = make_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    [e async for e in run_turn(g, tid, "Điểm IT1 2025?", None, sink=sink)]
    rt = Runtime(graph=None, saver=Saver(), qdrant=None, stack=AsyncExitStack(), sink=sink)
    await rt.delete_thread(tid)                       # ban ghi van dang "ghi" (cham 0,3 s)
    await drain()
    assert [r for r in sink.rows if r["thread_id"] == tid] == []


# ---------------------------------------------------------------- cau goi y (PLAN Dot 4 buoc B)
async def test_final_kem_cau_goi_y_theo_nganh_vua_hoi():
    g = make_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    final = (await collect(g, "Điểm IT1 2025?"))[-1]["data"]
    assert final["suggestions"] == ["Học phí ngành IT1?", "Tổ hợp môn xét tuyển ngành IT1?", "Chỉ tiêu ngành IT1?"]


async def test_hoi_lai_khong_co_cau_goi_y():
    g = make_graph({"Điểm kỹ thuật ô tô?": ro(calls=[T1(["kỹ thuật ô tô"], [2025])])})
    final = (await collect(g, "Điểm kỹ thuật ô tô?"))[-1]["data"]
    assert final["clarification"] and final["suggestions"] == []


async def test_cau_khung_hoang_khong_co_cau_goi_y():
    q = "em không muốn sống nữa, điểm IT1 2025 bao nhiêu"
    g = make_graph({q: ro(calls=[T1(["IT1"], [2025])])})
    final = (await collect(g, q))[-1]["data"]
    assert "096 306 1414" in final["answer"] and final["suggestions"] == []


# ---------------------------------------------------------------- ma luot cho 👍👎 (PLAN Dot 4 buoc C)
async def test_ma_luot_trong_final_trung_ban_ghi_log_va_moi_luot_mot_ma():
    sink, tid = Sink(), str(uuid.uuid4())
    g = make_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    finals = []
    for _ in range(2):
        events = [e async for e in run_turn(g, tid, "Điểm IT1 2025?", None, sink=sink)]
        finals.append(events[-1]["data"])
    await drain()
    ids = [f["turn_id"] for f in finals]
    assert all(uuid.UUID(i) for i in ids) and ids[0] != ids[1]
    assert [r["turn_id"] for r in sink.rows] == ids


async def test_log_tat_thi_khong_co_ma_luot():
    """Anh chot Q2 = b: log tat -> tat 👍👎; frontend an nut khi turn_id null."""
    g = make_graph({"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])})
    final = (await collect(g, "Điểm IT1 2025?"))[-1]["data"]
    assert final["turn_id"] is None
