"""Seam 2 cua PLAN - API (v1): create_app(runtime_factory) goi qua HTTP (httpx.ASGITransport).

Runtime gia: graph dung bang Router/tool/Synthesizer gia + InMemorySaver. Khong mang, khong Docker, khong OpenAI.
"""

import asyncio
import json
import uuid
from contextlib import asynccontextmanager

import httpx
import pytest
from app.api.main import create_app, with_deadline
from app.core.config import Settings
from app.graph.build import build_graph
from app.graph.nodes import GraphDeps
from test_graph_flow import (
    ASK,
    GROUPS,
    T1,
    T6,
    FakeRouter,
    Tools,
    ask_script,
    fake_synth,
    ro,
)
from test_run_turn import QUY_CHE, StreamingSynth

SCRIPT = {"Điểm IT1 2025?": ro(calls=[T1(["IT1"], [2025])])}


class FakeRuntime:
    def __init__(self, script=SCRIPT, health=None):
        self.graph = build_graph(GraphDeps(route=FakeRouter(script), tools=Tools().table(), program_group=GROUPS,
                                           synthesize=fake_synth))
        self.parts = health or {"postgres": "ok", "qdrant": "ok", "checkpointer": "ok"}
        self.closed = False

    async def health(self) -> dict:
        return {**self.parts, "dataset_version": "2026.1"}

    async def close(self) -> None:
        self.closed = True


def settings(**kw) -> Settings:
    return Settings(database_url="postgresql://khong-dung", **kw)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


@asynccontextmanager
async def client_for(rt, clock=None, **kw):
    async def factory():
        return rt

    app = create_app(factory, settings(**kw), **({"clock": clock} if clock else {}))
    # ASGITransport khong tu chay lifespan -> chay tay
    async with (app.router.lifespan_context(app),
                httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c):
        yield c


async def test_chat_tra_cau_tra_loi_dung_khuon():
    tid = str(uuid.uuid4())
    async with client_for(FakeRuntime()) as c:
        r = await c.post("/api/chat", json={"thread_id": tid, "message": "Điểm IT1 2025?"})
    assert r.status_code == 200
    body = r.json()
    assert body["thread_id"] == tid
    assert body["answer"].startswith("Kết quả tra cứu admission_scores.")
    assert body["metadata"]["intent"] == "ADMISSION_QUERY" and body["clarification"] is None
    assert "_state" not in body and "draft" not in body["metadata"]


async def test_thieu_thread_id_thi_server_tao_va_dung_lai_duoc_de_bam_nut_chon():
    async with client_for(FakeRuntime(ask_script())) as c:
        r1 = await c.post("/api/chat", json={"message": ASK})
        assert r1.status_code == 200
        body = r1.json()
        tid = str(uuid.UUID(body["thread_id"]))                 # dung dang UUID
        assert body["metadata"]["intent"] == "CLARIFICATION_NEEDED"
        assert [x["code"] for x in body["clarification"]["choices"]] == ["TE1", "TE-E2"]
        r2 = await c.post("/api/chat", json={"thread_id": tid, "message": "bấm nút", "choice": "TE-E2"})
    assert r2.json()["metadata"]["intent"] == "ADMISSION_QUERY" and r2.json()["clarification"] is None


async def test_body_sai_tra_422_invalid_request():
    async with client_for(FakeRuntime()) as c:
        bad_id = await c.post("/api/chat", json={"thread_id": "1", "message": "Điểm IT1 2025?"})
        no_msg = await c.post("/api/chat", json={"thread_id": str(uuid.uuid4())})
        too_long = await c.post("/api/chat", json={"message": "a" * 4001})
    for r in (bad_id, no_msg, too_long):
        assert r.status_code == 422
        assert r.json()["error_code"] == "INVALID_REQUEST" and r.json()["message"]


class SlowRouter:
    async def __call__(self, question, ctx, history, today):
        await asyncio.sleep(5)


async def test_loi_ngoai_graph_va_qua_thoi_gian_tra_500_khong_lo_chi_tiet():
    boom = FakeRuntime({"Điểm IT1 2025?": ValueError("chi tiet noi bo bi mat")})
    slow = FakeRuntime()
    slow.graph = build_graph(GraphDeps(route=SlowRouter(), tools=Tools().table(), synthesize=fake_synth))
    async with client_for(boom) as c:
        r1 = await c.post("/api/chat", json={"message": "Điểm IT1 2025?"})
    async with client_for(slow, turn_timeout_s=0.1) as c:
        r2 = await c.post("/api/chat", json={"message": "Điểm IT1 2025?"})
    for r in (r1, r2):
        assert r.status_code == 500
        body = r.json()
        assert body["error_code"] == "INTERNAL_ERROR"
        assert "Xin lỗi" in body["answer"] and "Sorry" in body["answer"]          # chua biet ngon ngu: song ngu
        assert "bi mat" not in r.text and "Traceback" not in r.text


async def test_health_ok_va_503_khi_mot_phan_hong():
    async with client_for(FakeRuntime()) as c:
        ok = await c.get("/api/health")
    broken = FakeRuntime(health={"postgres": "error", "qdrant": "ok", "checkpointer": "ok"})
    async with client_for(broken) as c:
        bad = await c.get("/api/health")
    assert ok.status_code == 200
    assert ok.json() == {"status": "ok", "postgres": "ok", "qdrant": "ok", "checkpointer": "ok",
                         "dataset_version": "2026.1", "budget": "ok"}
    assert bad.status_code == 503 and bad.json()["status"] == "error" and bad.json()["postgres"] == "error"


def sse(text: str) -> list[tuple[str, dict]]:
    """Tach luong SSE thanh [(event, data)]."""
    out = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


async def test_stream_luot_van_ban_gui_meta_token_final_done():
    rt = FakeRuntime(QUY_CHE)
    rt.graph = build_graph(GraphDeps(route=FakeRouter(QUY_CHE), tools=Tools().table(),
                                     synthesize=StreamingSynth("Sinh viên bị cảnh báo khi điểm thấp [{id}].")))
    tid = str(uuid.uuid4())
    async with client_for(rt) as c:
        r = await c.post("/api/chat/stream", json={"thread_id": tid, "message": "Điều kiện cảnh báo học tập?"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = sse(r.text)
    names = [e for e, _ in events]
    assert names[0] == "meta" and events[0][1] == {"thread_id": tid}
    assert names[-2:] == ["final", "done"] and "token" in names and "status" in names
    streamed = "".join(d["text"] for e, d in events if e == "token")
    final = events[-2][1]
    assert final["thread_id"] == tid and final["answer"].startswith(streamed)
    assert final["citations"][0]["title"] == "Quy chế đào tạo 2025"


async def test_stream_loi_ngoai_graph_gui_error_roi_done():
    async with client_for(FakeRuntime({"Điểm IT1 2025?": ValueError("chi tiet noi bo bi mat")})) as c:
        r = await c.post("/api/chat/stream", json={"message": "Điểm IT1 2025?"})
    events = sse(r.text)
    assert [e for e, _ in events][-2:] == ["error", "done"]
    assert events[-2][1]["error_code"] == "INTERNAL_ERROR" and "Sorry" in events[-2][1]["answer"]
    assert "bi mat" not in r.text


async def test_qua_tan_suat_tra_429_het_cua_so_thi_goi_lai_duoc():
    clock = Clock()
    q = {"message": "Điểm IT1 2025?"}
    async with client_for(FakeRuntime(), clock=clock, rate_limit_per_min=2) as c:
        for _ in range(5):
            assert (await c.get("/api/health")).status_code == 200        # health khong tinh
        assert (await c.post("/api/chat", json=q)).status_code == 200
        clock.t += 30
        assert (await c.post("/api/chat/stream", json=q)).status_code == 200
        over = await c.post("/api/chat", json=q)
        clock.t += 31                                                      # cau dau ra khoi cua so 60 s
        again = await c.post("/api/chat", json=q)
    assert over.status_code == 429 and over.json()["error_code"] == "RATE_LIMITED"
    assert over.headers["Retry-After"] == "30"
    assert again.status_code == 200


async def test_sau_proxy_doi_x_forwarded_for_khong_ne_duoc_gioi_han():
    """B09: client tu viet IP ben trai X-Forwarded-For; proxy (1 tang) noi IP that vao cuoi -> van bi dem chung."""
    q = {"message": "Điểm IT1 2025?"}
    async with client_for(FakeRuntime(), clock=Clock(), rate_limit_per_min=2, trusted_proxy_hops=1) as c:
        codes = [(await c.post("/api/chat", json=q,
                               headers={"X-Forwarded-For": f"9.9.9.{i}, 203.0.113.7"})).status_code for i in range(4)]
        other = await c.post("/api/chat", json=q, headers={"X-Forwarded-For": "9.9.9.1, 198.51.100.2"})
    assert codes == [200, 200, 429, 429]
    assert other.status_code == 200                                        # nguoi khac (IP that khac) khong bi lien luy


async def test_cors_cho_trinh_duyet_doc_retry_after():
    """Frontend khac origin: khong khai expose_headers thi trinh duyet giau Retry-After, o nhap khong dem nguoc."""
    hdr = {"Origin": "http://localhost:3000"}
    q = {"message": "Điểm IT1 2025?"}
    async with client_for(FakeRuntime(), clock=Clock(), rate_limit_per_min=1) as c:
        assert (await c.post("/api/chat", json=q, headers=hdr)).status_code == 200
        over = await c.post("/api/chat", json=q, headers=hdr)
    assert over.status_code == 429
    assert "retry-after" in over.headers.get("access-control-expose-headers", "").lower()


async def test_clarification_co_prompt_qua_api():
    async with client_for(FakeRuntime(ask_script())) as c:
        body = (await c.post("/api/chat", json={"message": ASK})).json()
    assert body["clarification"]["prompt"].startswith('"kỹ thuật ô tô" có thể là')
    assert "TE1" not in body["clarification"]["prompt"]


class GateRouter:
    """Router dung cho toi khi `gate` mo: giu luot dau dang chay de gui luot thu hai."""

    def __init__(self):
        self.gate, self.entered = asyncio.Event(), asyncio.Event()

    async def __call__(self, question, ctx, history, today):
        self.entered.set()
        await self.gate.wait()
        return SCRIPT["Điểm IT1 2025?"]


async def test_hai_cau_cung_luc_tren_mot_thread_thi_cau_sau_nhan_409():
    router = GateRouter()
    rt = FakeRuntime()
    rt.graph = build_graph(GraphDeps(route=router, tools=Tools().table(), synthesize=fake_synth))
    tid, q = str(uuid.uuid4()), "Điểm IT1 2025?"
    async with client_for(rt) as c:
        first = asyncio.create_task(c.post("/api/chat", json={"thread_id": tid, "message": q}))
        await router.entered.wait()
        busy = await c.post("/api/chat/stream", json={"thread_id": tid, "message": q})
        other = asyncio.create_task(c.post("/api/chat", json={"message": q}))   # thread khac: khong bi chan
        router.gate.set()
        assert (await first).status_code == 200 and (await other).status_code == 200
        after = await c.post("/api/chat", json={"thread_id": tid, "message": q})
    assert busy.status_code == 409 and busy.json()["error_code"] == "THREAD_BUSY"
    assert after.status_code == 200                                      # xong luot dau thi thread mo lai


async def test_cors_chi_cho_origin_da_khai_bao():
    pre = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    async with client_for(FakeRuntime(), cors_origins="http://localhost:3000, https://hust-chat.vercel.app") as c:
        ok = await c.options("/api/chat", headers={"Origin": "https://hust-chat.vercel.app", **pre})
        stranger = await c.options("/api/chat", headers={"Origin": "https://evil.example", **pre})
    assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == "https://hust-chat.vercel.app"
    assert "access-control-allow-origin" not in stranger.headers


async def test_cau_thong_bao_tra_trich_dan_kenh_khong_danh_so():
    """Review 2026-11-27: node announcement dua trich dan {title, url} khong co `n` -> Citation bat buoc n gay 500."""
    q = "Viện CNTT có thông báo gì?"
    script = {q: ro(intent="ANNOUNCEMENT_QUERY", calls=[T6(["Viện CNTT"])])}
    async with client_for(FakeRuntime(script)) as c:
        r = await c.post("/api/chat", json={"message": q})
        s = await c.post("/api/chat/stream", json={"message": q})
    assert r.status_code == 200 and r.json()["metadata"]["intent"] == "ANNOUNCEMENT_QUERY"
    assert r.json()["citations"] == [{"n": None, "title": "Trường CNTT&TT", "url": "https://soict.hust.edu.vn/",
                                      "location": None}]
    assert [e for e, _ in sse(s.text)][-2:] == ["final", "done"]


async def test_het_gio_khi_dang_cho_ben_nhan_van_bao_timeout_khong_huy_ca_task():
    """Review 2026-11-27: asyncio.timeout boc qua `yield` thi het gio luc ben nhan dang ban (vd. Starlette dang send)
    se HUY task ngoai generator -> CancelledError khong duoc doi thanh TimeoutError, luong SSE dut khong co error/done."""
    async def two_events():
        yield 1
        await asyncio.sleep(0.01)
        yield 2

    gen = with_deadline(two_events(), 0.05)
    assert await anext(gen) == 1
    await asyncio.sleep(0.1)                          # ben nhan cham: het gio xay ra NGOAI generator
    with pytest.raises(TimeoutError):
        await anext(gen)


# ================================================================ ghi log tung luot (PLAN - Dot 2 buoc D)
async def test_ca_hai_endpoint_ghi_log_khi_runtime_co_sink():
    from test_run_turn import Sink, drain
    rt, sink = FakeRuntime(), Sink()
    rt.sink = sink
    async with client_for(rt) as c:
        await c.post("/api/chat", json={"thread_id": str(uuid.uuid4()), "message": "Điểm IT1 2025?"})
        await c.post("/api/chat/stream", json={"thread_id": str(uuid.uuid4()), "message": "Điểm IT1 2025?"})
    await drain()
    assert len(sink.rows) == 2 and all(r["intent"] == "ADMISSION_QUERY" for r in sink.rows)


async def test_health_log_hong_khong_lam_server_bao_loi():
    """PLAN Dot 2 buoc E: turn_log chi de bao — log hong khong duoc lam health 503 (frontend bao mat ket noi)."""
    rt = FakeRuntime(health={"postgres": "ok", "qdrant": "ok", "checkpointer": "ok", "turn_log": "error"})
    async with client_for(rt) as c:
        r = await c.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["turn_log"] == "error"


# ================================================================ tran chi phi ngay (PLAN - Dot 3 buoc B)
async def test_qua_tran_ngay_tra_503_kem_cau_mau_ca_hai_endpoint():
    q = {"message": "Điểm IT1 2025?"}
    async with client_for(FakeRuntime(), daily_turn_cap=1) as c:
        first = await c.post("/api/chat", json=q)
        over = await c.post("/api/chat", json=q)
        over_stream = await c.post("/api/chat/stream", json=q)
        health = await c.get("/api/health")
    assert first.status_code == 200
    for r in (over, over_stream):
        assert r.status_code == 503 and r.json()["error_code"] == "DAILY_LIMIT"
        assert "ts.hust.edu.vn" in r.json()["answer"]
    # health chi bao con / het (khong lo so tien ra ngoai); het tran khong lam health 503
    assert health.status_code == 200 and health.json()["budget"] == "exhausted"


async def test_luot_da_chay_duoc_cong_vao_tran_ngay():
    q = {"message": "Điểm IT1 2025?"}
    async with client_for(FakeRuntime(), daily_turn_cap=2) as c:
        codes = [(await c.post("/api/chat", json=q)).status_code for _ in range(3)]
    assert codes == [200, 200, 503]


class SeededRuntime(FakeRuntime):
    """Runtime gia co log: hom nay da chay `turns` luot truoc khi khoi dong lai."""

    def __init__(self, turns=0, fail=False):
        super().__init__()
        self.turns, self.fail, self.since = turns, fail, None

    async def spent_since(self, since):
        if self.fail:
            raise RuntimeError("db hong")
        self.since = since
        return 0.0, self.turns


async def test_khoi_dong_lai_giua_ngay_khong_xoa_so_luot_da_chay():
    q = {"message": "Điểm IT1 2025?"}
    rt = SeededRuntime(turns=1)
    async with client_for(rt, daily_turn_cap=2) as c:
        codes = [(await c.post("/api/chat", json=q)).status_code for _ in range(2)]
    assert codes == [200, 503]
    assert rt.since.hour == 0 and rt.since.utcoffset().total_seconds() == 7 * 3600     # 0 gio gio VN


async def test_doc_chi_phi_hom_nay_loi_server_van_chay():
    async with client_for(SeededRuntime(fail=True), daily_turn_cap=2) as c:
        r = await c.post("/api/chat", json={"message": "Điểm IT1 2025?"})
    assert r.status_code == 200


# ================================================================ B08 xoa hoi thoai o may chu (PLAN - Dot 3 buoc D)
class DeletingRuntime(FakeRuntime):
    def __init__(self):
        super().__init__()
        self.deleted = []

    async def delete_thread(self, tid: str) -> None:
        self.deleted.append(tid)


async def test_xoa_hoi_thoai_goi_runtime_tra_204():
    rt, tid = DeletingRuntime(), str(uuid.uuid4())
    async with client_for(rt) as c:
        r = await c.delete(f"/api/threads/{tid}")
    assert r.status_code == 204 and rt.deleted == [tid]


async def test_xoa_thread_id_khong_phai_uuid_tra_422():
    rt = DeletingRuntime()
    async with client_for(rt) as c:
        r = await c.delete("/api/threads/khong-phai-uuid")
    assert r.status_code == 422 and r.json()["error_code"] == "INVALID_REQUEST" and rt.deleted == []


async def test_xoa_hoi_thoai_dang_tra_loi_tra_409():
    """Dang chay luot thi khong xoa: luot do se ghi checkpoint lai ngay sau khi xoa."""
    rt, tid = DeletingRuntime(), str(uuid.uuid4())

    async def slow(payload, issues, on_token=None):
        await asyncio.sleep(0.3)
        return await fake_synth(payload, issues)

    rt.graph = build_graph(GraphDeps(route=FakeRouter(SCRIPT), tools=Tools().table(), program_group=GROUPS,
                                     synthesize=slow))
    async with client_for(rt) as c:
        turn = asyncio.create_task(c.post("/api/chat", json={"thread_id": tid, "message": "Điểm IT1 2025?"}))
        await asyncio.sleep(0.1)
        busy = await c.delete(f"/api/threads/{tid}")
        await turn
        after = await c.delete(f"/api/threads/{tid}")
    assert busy.status_code == 409 and busy.json()["error_code"] == "THREAD_BUSY"
    assert after.status_code == 204 and rt.deleted == [tid]


async def test_cors_cho_phep_delete():
    hdr = {"Origin": "http://localhost:3000", "Access-Control-Request-Method": "DELETE"}
    async with client_for(DeletingRuntime()) as c:
        r = await c.options(f"/api/threads/{uuid.uuid4()}", headers=hdr)
    assert r.status_code == 200 and "DELETE" in r.headers["access-control-allow-methods"]


async def test_x_forwarded_for_nhieu_dong_header_khong_ne_duoc_gioi_han():
    """Review dot 3: proxy co the THEM mot dong header moi thay vi noi vao dong client gui. Doc moi dong (khong chi
    dong dau, do client viet) roi moi lay phan tu thu N tu phai."""
    q = {"message": "Điểm IT1 2025?"}
    async with client_for(FakeRuntime(), clock=Clock(), rate_limit_per_min=2, trusted_proxy_hops=1) as c:
        codes = []
        for i in range(3):
            hdrs = [("X-Forwarded-For", f"9.9.9.{i}"), ("X-Forwarded-For", "203.0.113.7")]
            codes.append((await c.post("/api/chat", json=q, headers=httpx.Headers(hdrs))).status_code)
    assert codes == [200, 200, 429]


async def test_xoa_co_gioi_han_rieng_khong_bi_chan_vi_vua_hoi_nhieu():
    """Review dot 3: hoi gan het 20 cau/phut roi don lich su (xoa nhieu hoi thoai) khong duoc bi 429."""
    rt, q = DeletingRuntime(), {"message": "Điểm IT1 2025?"}
    async with client_for(rt, clock=Clock(), rate_limit_per_min=2, delete_rate_limit_per_min=3) as c:
        chats = [(await c.post("/api/chat", json=q)).status_code for _ in range(2)]
        deletes = [(await c.delete(f"/api/threads/{uuid.uuid4()}")).status_code for _ in range(4)]
    assert chats == [200, 200] and deletes == [204, 204, 204, 429]


# ================================================================ 👍👎 + gop y (PLAN Dot 4 buoc C)
class FeedbackSink:
    def __init__(self, fail=False):
        self.rows, self.feedback, self.fail = [], [], fail

    async def write(self, row):
        self.rows.append(row)

    async def write_feedback(self, **fb):
        if self.fail:
            raise RuntimeError("db hong")
        self.feedback.append(fb)


def logged_runtime(fail=False):
    rt = FakeRuntime()
    rt.sink = FeedbackSink(fail)
    return rt


def fb(**kw):
    return {"thread_id": str(uuid.uuid4()), "turn_id": str(uuid.uuid4()), "rating": "down", **kw}


async def test_ca_hai_endpoint_tra_ma_luot_khi_log_bat():
    async with client_for(logged_runtime()) as c:
        r = await c.post("/api/chat", json={"thread_id": str(uuid.uuid4()), "message": "Điểm IT1 2025?"})
        s = await c.post("/api/chat/stream", json={"thread_id": str(uuid.uuid4()), "message": "Điểm IT1 2025?"})
    final = dict(sse(s.text))["final"]
    assert uuid.UUID(r.json()["turn_id"]) and uuid.UUID(final["turn_id"])


async def test_log_tat_ma_luot_null():
    async with client_for(FakeRuntime()) as c:
        r = await c.post("/api/chat", json={"thread_id": str(uuid.uuid4()), "message": "Điểm IT1 2025?"})
    assert r.json()["turn_id"] is None


async def test_gop_y_luu_qua_sink_tra_204():
    rt, body = logged_runtime(), fb(reason="sai_thong_tin", comment="Điểm IT1 sai")
    async with client_for(rt) as c:
        r = await c.post("/api/feedback", json=body)
    assert r.status_code == 204
    assert rt.sink.feedback == [{"thread_id": body["thread_id"], "turn_id": body["turn_id"], "rating": "down",
                                 "reason": "sai_thong_tin", "comment": "Điểm IT1 sai"}]


@pytest.mark.parametrize("bad", [
    {"rating": "meh"}, {"reason": "ly_do_la"}, {"comment": "x" * 501}, {"turn_id": "khong-phai-uuid"},
])
async def test_gop_y_sai_khuon_tra_422(bad):
    rt = logged_runtime()
    async with client_for(rt) as c:
        r = await c.post("/api/feedback", json=fb(**bad))
    assert r.status_code == 422 and r.json()["error_code"] == "INVALID_REQUEST" and rt.sink.feedback == []


async def test_log_tat_gop_y_tra_503_feedback_off():
    async with client_for(FakeRuntime()) as c:
        r = await c.post("/api/feedback", json=fb())
    assert r.status_code == 503 and r.json()["error_code"] == "FEEDBACK_OFF"


async def test_gop_y_loi_db_tra_500():
    async with client_for(logged_runtime(fail=True)) as c:
        r = await c.post("/api/feedback", json=fb())
    assert r.status_code == 500 and r.json()["error_code"] == "INTERNAL_ERROR"


async def test_gop_y_co_gioi_han_rieng():
    async with client_for(logged_runtime(), feedback_rate_limit_per_min=2, rate_limit_per_min=1) as c:
        codes = [(await c.post("/api/feedback", json=fb())).status_code for _ in range(3)]
    assert codes == [204, 204, 429]


async def test_het_tran_ngay_van_gop_y_duoc():
    async with client_for(logged_runtime(), daily_turn_cap=0) as c:
        r = await c.post("/api/feedback", json=fb(rating="up"))
    assert r.status_code == 204
