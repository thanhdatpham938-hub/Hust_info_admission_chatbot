"""Ban ghi mot luot (PLAN - Dot 2 buoc D trace va log (v1)). Ham thuan, khong DB, khong OpenAI."""

from app.observability.turn_log import build_log_row

PII = "em sđt 0912345678, mssv 20215123"


def state():
    turn = {"question": f"Điểm IT1 2025? {PII}", "answer": f"Điểm chuẩn IT1 2025 là 29,19 [1]. Bạn {PII}",
            "intent_final": "ADMISSION_QUERY", "language": "vi", "fallback_reason": None, "error_code": None,
            "used_template": False, "retry": 1, "drafts": [f"nháp {PII}"],
            "router": {"topic": "tuyen_sinh", "need": f"Điểm IT1 {PII}", "language": "vi", "fixes": []},
            "calls": [{"tool": "rag_search", "args": {"query": f"hỏi {PII}", "years": [2025]}}],
            "results": [{"status": "ok", "resolved": []}],
            "evidence": {"allowed": [20215123.0], "tables": [{"hoc_phi": "20215123"}]}}
    return {"turn": turn}


MARKS = {"start": 0.0, "routing": 0.1, "searching": 2.5, "writing": 2.9, "first_token": 3.4, "checking": 5.0,
         "final": 5.2}
USAGE = [{"kind": "chat", "model": "gpt-4o-mini", "in": 9800, "cached": 9300, "out": 100},
         {"kind": "chat", "model": "gpt-4o-mini", "in": 2000, "cached": 0, "out": 300}]


def test_cot_roi_va_thoi_gian():
    row = build_log_row(state(), MARKS, USAGE, "tid-1", "abc123")
    assert (row["thread_id"], row["intent"], row["rewrites"], row["prompt_version"]) == ("tid-1", "ADMISSION_QUERY",
                                                                                          1, "abc123")
    assert (row["ttft_ms"], row["total_ms"]) == (3400, 5200) and not row["cancelled"]
    assert row["stage_ms"] == {"routing": 2400, "searching": 400, "writing": 2100, "checking": 200}
    assert (row["tokens_in"], row["tokens_cached"], row["tokens_out"]) == (11800, 9300, 400)
    assert row["cost_usd"] is not None and row["cost_usd"] > 0


def test_che_chu_nguoi_dung_va_llm_khong_che_evidence():
    row = build_log_row(state(), MARKS, USAGE, "tid-1", "abc123")
    text = str({k: v for k, v in row.items() if k != "trace"}) + str({k: v for k, v in row["trace"].items()
                                                                       if k != "evidence"})
    assert "0912345678" not in text and "20215123" not in text and "[SĐT]" in row["question"]
    assert "[MSSV]" in row["trace"]["drafts"][0] and "[SĐT]" in row["trace"]["tools"][0]["args"]["query"]
    assert row["trace"]["evidence"]["tables"] == [{"hoc_phi": "20215123"}]       # du lieu DB: giu nguyen (Q3)


def test_luot_bi_huy_khong_co_final():
    """Q2 (anh chot 2026-12-04): dong trang giua chung -> van ghi, danh dau bi huy, thoi gian den moc cuoi."""
    marks = {"start": 0.0, "routing": 0.1, "searching": 2.5}
    row = build_log_row({"turn": {"question": "Điểm IT1?"}}, marks, [], "tid-2", "abc123")
    assert row["cancelled"] and row["total_ms"] == 2500 and row["ttft_ms"] is None and row["answer"] == ""


def test_khong_stream_thi_ttft_la_final():
    marks = {"start": 0.0, "final": 0.05}                                           # cau chao: cong chan, khong LLM
    row = build_log_row({"turn": {"question": "xin chào", "answer": "Chào bạn!", "fallback_reason": "greeting"}},
                        marks, [], "tid-3", "abc123")
    assert row["ttft_ms"] == 50 and row["cost_usd"] == 0 and row["fallback_reason"] == "greeting"
