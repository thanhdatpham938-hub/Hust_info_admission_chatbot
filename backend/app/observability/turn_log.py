"""Ban ghi mot luot cho log server (PLAN - Dot 2 buoc D trace va log (v1)). Ham thuan: khong I/O ngoai doc prompt.

Cot roi (loc nhanh bang SQL o buoc E) + `trace` (trace_of, da che). Che (redact) CHU nguoi dung / LLM viet: cau hoi,
cau tra loi, ban nhap, `need`, `fixes`, chuoi trong tham so tool, loi verify. KHONG che `evidence` / ket qua tool (du
lieu DB — anh chot Q3 2026-12-02).
"""

import hashlib
from functools import lru_cache
from pathlib import Path

from app.core.usage import cost_usd
from app.graph.trace import trace_of
from app.observability.redact import redact

STAGES = ("routing", "searching", "writing", "checking")     # ten su kien `status` (run.py)
PROMPTS = Path(__file__).resolve().parent.parent / "graph" / "prompts"


@lru_cache
def prompt_version() -> str:
    """12 ky tu hash cua prompt Router + vi du + Synthesizer: so do truoc / sau khi sua prompt (dot 5)."""
    h = hashlib.sha256()
    for name in ("router.md", "router_examples.json", "synthesizer.md"):
        p = PROMPTS / name
        h.update(p.read_bytes() if p.exists() else b"")
    return h.hexdigest()[:12]


def _deep(value):
    """Che moi chuoi trong dict / list (tham so tool, loi verify)."""
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [_deep(v) for v in value]
    if isinstance(value, dict):
        return {k: _deep(v) for k, v in value.items()}
    return value


def _redacted_trace(turn: dict) -> dict:
    t = trace_of(turn)
    t["question"], t["answer"] = redact(t["question"]), redact(t["answer"])
    t["drafts"] = [redact(d) for d in t["drafts"]]
    t["verify_log"] = _deep(t["verify_log"])
    if t["router"]:
        t["router"] = {**t["router"], "need": redact(t["router"].get("need")), "fixes": _deep(t["router"].get("fixes"))}
    t["tools"] = [{**x, "args": _deep(x["args"])} for x in t["tools"]]
    return t


def _ms(seconds: float | None) -> int | None:
    return None if seconds is None else round(seconds * 1000)


def _stage_ms(marks: dict[str, float]) -> dict[str, int]:
    """Moi buoc keo dai toi moc ke tiep (buoc khac hoac final); `first_token` nam trong buoc 'writing'."""
    points = sorted((t, name) for name, t in marks.items() if name in (*STAGES, "final"))
    return {name: _ms(points[i + 1][0] - t) for i, (t, name) in enumerate(points)
            if name in STAGES and i + 1 < len(points)}


def build_log_row(state: dict, marks: dict[str, float], usage: list[dict], thread_id: str,
                  prompt_ver: str) -> dict:
    """marks: giay ke tu luc bat dau luot ('start', ten buoc status, 'first_token', 'final'). Khong co 'final' = luot
    bi huy (nguoi dung dong trang — anh chot Q2 2026-12-04)."""
    turn = state.get("turn") or {}
    cancelled = "final" not in marks
    first = marks.get("first_token")
    return {
        "thread_id": thread_id,
        "question": redact(turn.get("question") or ""),
        "answer": "" if cancelled else redact(turn.get("answer") or ""),
        "intent": turn.get("intent_final"), "fallback_reason": turn.get("fallback_reason"),
        "error_code": turn.get("error_code"), "language": turn.get("language"),
        "used_template": bool(turn.get("used_template")), "rewrites": turn.get("retry", 0),
        "cancelled": cancelled,
        "ttft_ms": _ms(first if first is not None else (None if cancelled else marks["final"])),
        "total_ms": _ms(max(marks.values()) if marks else 0.0),
        "stage_ms": _stage_ms(marks),
        "tokens_in": sum(r["in"] for r in usage), "tokens_cached": sum(r["cached"] for r in usage),
        "tokens_out": sum(r["out"] for r in usage), "cost_usd": cost_usd(usage),
        "prompt_version": prompt_ver,
        "trace": _redacted_trace(turn),
    }
