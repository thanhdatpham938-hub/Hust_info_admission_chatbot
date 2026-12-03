"""Dem token tung luot (PLAN - Dot 2 buoc D trace va log (v1)). Client OpenAI gia, khong goi API."""

import asyncio
from types import SimpleNamespace

from app.core.usage import cost_usd, metered, usage_scope


def usage(i, o, cached=0):
    return SimpleNamespace(prompt_tokens=i, completion_tokens=o,
                           prompt_tokens_details=SimpleNamespace(cached_tokens=cached))


class FakeCompletions:
    def __init__(self, delay=0.0):
        self.delay = delay

    async def parse(self, **kw):
        await asyncio.sleep(self.delay)
        return SimpleNamespace(usage=usage(100, 10, 80))

    async def create(self, **kw):
        if kw.get("stream"):
            async def gen():
                yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="Điểm"))], usage=None)
                yield SimpleNamespace(choices=[], usage=usage(200, 30, 150))      # manh cuoi (include_usage)
            return gen()
        return SimpleNamespace(usage=usage(50, 5))


class FakeEmbeddings:
    async def create(self, **kw):
        return SimpleNamespace(usage=SimpleNamespace(prompt_tokens=12, total_tokens=12))


def client(delay=0.0):
    return SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions(delay)), embeddings=FakeEmbeddings())


async def test_gom_parse_create_stream_va_embedding():
    c = metered(client())
    with usage_scope() as rec:
        await c.chat.completions.parse(model="gpt-4o-mini")
        await c.chat.completions.create(model="gpt-4o-mini")
        stream = await c.chat.completions.create(model="gpt-4o-mini", stream=True)
        chunks = [ch async for ch in stream]
        await c.embeddings.create(model="text-embedding-3-large", input="x")
    assert len(chunks) == 2                                           # stream van di qua nguyen ven
    assert [(r["kind"], r["in"], r["cached"], r["out"]) for r in rec] == [
        ("chat", 100, 80, 10), ("chat", 50, 0, 5), ("chat", 200, 150, 30), ("embed", 12, 0, 0)]


async def test_ngoai_scope_khong_ghi():
    c = metered(client())
    await c.chat.completions.parse(model="gpt-4o-mini")              # khong loi, khong ghi vao dau ca
    with usage_scope() as rec:
        pass
    assert rec == []


async def test_hai_luot_song_song_khong_lan_so():
    c = metered(client(delay=0.01))

    async def turn(n):
        with usage_scope() as rec:
            for _ in range(n):
                await c.chat.completions.parse(model="gpt-4o-mini")
            return len(rec)
    assert await asyncio.gather(turn(1), turn(3)) == [1, 3]


def test_chi_phi_theo_bang_gia():
    rec = [{"kind": "chat", "model": "gpt-4o-mini", "in": 1_000_000, "cached": 1_000_000, "out": 1_000_000}]
    assert round(cost_usd(rec), 4) == round(0.075 + 0.60, 4)            # vao toan bo da cache
    assert cost_usd([{**rec[0], "model": "model-la"}]) is None           # model chua co gia: khong doan
