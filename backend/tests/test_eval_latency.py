"""Do TTFT qua API (PLAN - Dot 2 buoc C do dau cuoi (v1), C3): scripts/eval_latency.py. Client gia, khong can server."""

import pytest
from eval_latency import measure, parse_sse, percentile, timing

STREAM = ["event: meta", 'data: {"thread_id": "t"}', "", "event: status", 'data: {"step": "routing"}', "",
          "event: token", 'data: {"text": "Điểm"}', "", "event: final", 'data: {"answer": "Điểm 29,19"}', "",
          "event: done", "data: {}", ""]


def test_doc_luong_sse():
    assert [e for e, _ in parse_sse(STREAM)] == ["meta", "status", "token", "final", "done"]
    assert parse_sse(STREAM)[2][1] == {"text": "Điểm"}


def test_ttft_la_token_dau_tien_neu_co_stream():
    ev = [(0.2, "meta", {}), (1.5, "token", {}), (1.6, "token", {}), (3.0, "final", {})]
    assert timing(ev) == {"ttft": 1.5, "total": 3.0, "stream": True}


def test_khong_stream_thi_ttft_la_final():
    """Bang so lieu / cau mau: cau tra loi den mot lan o su kien final."""
    ev = [(0.1, "meta", {}), (0.5, "status", {}), (2.2, "final", {})]
    assert timing(ev) == {"ttft": 2.2, "total": 2.2, "stream": False}


def test_phan_vi():
    xs = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
    assert percentile(xs, 50) == 5.0 and percentile(xs, 95) == 10.0


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


async def test_429_cho_dung_retry_after_va_khong_tinh_thoi_gian_cho():
    clock, waited = Clock(), []
    calls = {"n": 0}

    async def sleep(s):
        waited.append(s)
        clock.t += s

    async def send(question):
        calls["n"] += 1
        if calls["n"] == 1:
            return 429, 7, None

        async def lines():
            for ln in STREAM:
                if ln.startswith("event: token"):
                    clock.t += 1.2
                if ln.startswith("event: final"):
                    clock.t += 0.8
                yield ln
        return 200, 0, lines()

    r = await measure(send, "Điểm IT1 2025?", clock=clock, sleep=sleep)
    assert waited == [7] and calls["n"] == 2
    assert r["ttft"] == pytest.approx(1.2) and r["total"] == pytest.approx(2.0) and r["stream"]
