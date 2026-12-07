"""Vet mot luot theo tung chang (PLAN - Sua loi P0 (v1), buoc 0). Ham thuan: chi doc `turn`, khong I/O.

Muc dich: khi cau tra loi sai, chi ra sai o chang nao (Router, tool, retrieval, sinh cau, kiem). Bao cao do cu chi
luu cau cuoi nen khong biet. Hien chi scripts/eval_synth.py ghi vet ra file; server chua ghi (cau hoi nguoi dung la
du lieu rieng tu, de lam cung Langfuse Tuan 6). Dict tra ve la JSON thuan.
"""


def _retrieval(result: dict) -> list[dict]:
    chunks = (result.get("data") or {}).get("chunks") or []
    return [{"chunk_id": c.get("chunk_id"), "rank": c.get("rank"), "dense_score": c.get("dense_score"),
             "dieu_no": c.get("dieu_no"), "heading": c.get("heading")} for c in chunks]


def trace_of(turn: dict) -> dict:
    router = turn.get("router") or {}
    calls, results = turn.get("calls") or [], turn.get("results") or []
    tools, retrieval = [], []
    for c, r in zip(calls, results):
        # resolved: MA tool da nhan dang (Router hay dien ten) — cham tham so nganh / phuong thuc AC6 (PLAN Dot 2 C1)
        tools.append({"tool": c["tool"], "args": c["args"], "status": r.get("status"),
                      "missing": r.get("missing") or [],
                      "resolved": [{"entity_type": x["entity_type"], "codes": x["codes"]}
                                   for x in r.get("resolved") or []]})
        if c["tool"] == "rag_search":
            retrieval.append(_retrieval(r))
    return {
        "question": turn.get("question"),
        "router": {k: router.get(k) for k in ("topic", "need", "language", "fixes")} if router else None,
        "tools": tools,
        "retrieval": retrieval,
        "evidence": turn.get("evidence"),
        "drafts": turn.get("drafts") or [],
        "verify_log": turn.get("verify_log") or [],
        "answer": turn.get("answer", ""),
        "intent": turn.get("intent_final"),
        "fallback_reason": turn.get("fallback_reason"),
        "used_template": bool(turn.get("used_template")),
        "rewrites": turn.get("retry", 0),
        "crisis": bool(turn.get("crisis")),           # PLAN Dot 3 buoc C: luot co khoi ho tro
    }
