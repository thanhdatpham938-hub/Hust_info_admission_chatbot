"""Dem token moi lan goi OpenAI trong MOT luot (PLAN - Dot 2 buoc D trace va log (v1)).

  usage_scope()   contextvar gom ban ghi token cua luot dang chay (run_turn mo); ngoai scope -> khong ghi gi
  metered(client) boc chat.completions.parse / create (ca stream) va embeddings.create; cac thuoc tinh khac di qua

Vi sao contextvar: nhieu luot chay song song tren server, moi luot mot context — so khong lan. Node LangGraph chay
trong task tao tu context cua run_turn nen thay cung danh sach.
Stream: OpenAI chi tra `usage` o manh cuoi khi goi co stream_options={"include_usage": True} (synthesizer.generate).
Script do (eval_*) giu lop Usage rieng; metered chi ghi khi co usage_scope nen khong doi so cua chung (Q3).
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from app.core.config import PRICES

_current: ContextVar[list[dict] | None] = ContextVar("turn_usage", default=None)


@contextmanager
def usage_scope() -> Iterator[list[dict]]:
    records: list[dict] = []
    token = _current.set(records)
    try:
        yield records
    finally:
        try:
            _current.reset(token)
        except ValueError:                    # generator bi dong o context khac (vd thu gom rac): khong lam vang loi
            _current.set(None)


def _record(kind: str, model: str | None, u) -> None:
    records = _current.get()
    if records is None or u is None:
        return
    cached = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
    records.append({"kind": kind, "model": model, "in": getattr(u, "prompt_tokens", 0) or 0, "cached": cached,
                    "out": getattr(u, "completion_tokens", 0) or 0})


def cost_usd(records: list[dict]) -> float | None:
    """Tong chi phi; co model chua co gia -> None (khong doan)."""
    total = 0.0
    for r in records:
        price = PRICES.get(r["model"] or "")
        if price is None:
            return None
        p_in, p_cached, p_out = price
        total += (p_in * (r["in"] - r["cached"]) + p_cached * r["cached"] + p_out * r["out"]) / 1e6
    return total


class _Stream:
    """Cho stream di qua nguyen ven; ghi `usage` khi gap manh cuoi."""

    def __init__(self, inner, model):
        self.inner, self.model = inner, model

    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        async for chunk in self.inner:
            if getattr(chunk, "usage", None) is not None:
                _record("chat", self.model, chunk.usage)
            yield chunk


class _Completions:
    def __init__(self, inner):
        self.inner = inner

    async def parse(self, **kw):
        r = await self.inner.parse(**kw)
        _record("chat", kw.get("model"), getattr(r, "usage", None))
        return r

    async def create(self, **kw):
        r = await self.inner.create(**kw)
        if kw.get("stream"):
            return _Stream(r, kw.get("model"))
        _record("chat", kw.get("model"), getattr(r, "usage", None))
        return r


class _Embeddings:
    def __init__(self, inner):
        self.inner = inner

    async def create(self, **kw):
        r = await self.inner.create(**kw)
        _record("embed", kw.get("model"), getattr(r, "usage", None))
        return r


class _Chat:
    def __init__(self, inner):
        self.completions = _Completions(inner.completions)


class _Metered:
    def __init__(self, inner):
        self._inner = inner
        self.chat = _Chat(inner.chat)
        if hasattr(inner, "embeddings"):
            self.embeddings = _Embeddings(inner.embeddings)

    def __getattr__(self, name):              # close(), with_options()... di thang toi client that
        return getattr(self._inner, name)


def metered(client):
    return _Metered(client)
