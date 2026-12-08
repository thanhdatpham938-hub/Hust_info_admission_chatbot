"""Doc log tung luot (PLAN - Dot 2 buoc E luu log Postgres (v1)): ham thuan cua scripts/review_logs.py, khong DB."""

from datetime import datetime, timezone

from review_logs import pick_cases, summarize, to_case_rows


def r(**kw):
    base = {"created_at": datetime(2026, 12, 4, 10, tzinfo=timezone.utc), "question": "Điểm IT1 2025?",
            "answer": "29,19", "intent": "ADMISSION_QUERY", "fallback_reason": None, "error_code": None,
            "used_template": False, "rewrites": 0, "cancelled": False, "ttft_ms": 2000, "total_ms": 3000,
            "cost_usd": 0.001}
    return {**base, **kw}


ROWS = [
    r(),
    r(question="xin chào", fallback_reason="greeting", ttft_ms=50, total_ms=50, cost_usd=0),
    r(question="Học phí đóng thế nào?", fallback_reason="low_confidence", ttft_ms=4000, total_ms=6000),
    r(question="Thời tiết?", fallback_reason="off_topic", intent="GENERAL_OFF_TOPIC"),
    r(question="Quy chế cảnh báo?", rewrites=1, ttft_ms=3000, total_ms=8000),
    r(question="Điểm TE1?", error_code="LLM_ERROR", fallback_reason="llm_error"),
    r(question="Điều kiện tốt nghiệp?", cancelled=True, answer="", ttft_ms=None, total_ms=4000,
      created_at=datetime(2026, 12, 5, 9, tzinfo=timezone.utc), cost_usd=0.002),
]


def test_tong_hop():
    s = summarize(ROWS, tz=timezone.utc)                    # review: ngay theo mui gio truyen vao, khong phu thuoc may
    assert s["n"] == 7 and s["errors"] == 1 and s["cancelled"] == 1 and s["rewrites"] == 1
    assert s["by_reason"]["greeting"] == 1 and s["by_reason"]["trả lời"] == 2
    assert s["cost_by_day"] == {"2026-12-04": 0.005, "2026-12-05": 0.002}
    assert s["ttft_p50"] == 2000 and s["ttft_p95"] == 4000           # bo luot bi huy (khong co TTFT)


def test_chon_luot_dang_xem_bo_cau_chao_binh_thuong():
    picked = [x["question"] for x in pick_cases(ROWS)]
    assert picked == ["Học phí đóng thế nào?", "Thời tiết?", "Quy chế cảnh báo?", "Điểm TE1?", "Điều kiện tốt nghiệp?"]


def test_xuat_ca_nhap_cung_cot_synth_cases():
    rows = to_case_rows(pick_cases(ROWS), "2026-12-05")
    assert rows[0]["id"] == "L20261205-01" and rows[0]["source"] == "log_2026-12-05" and rows[0]["duyet"] == ""
    assert set(rows[0]) == {"id", "group", "source", "question", "tool_ky_vong", "doan_dung", "phai_co",
                            "khong_duoc_co", "nguon_dap_an", "cham_tay", "duyet"}
    assert "low_confidence" in rows[0]["nguon_dap_an"]


def test_ma_ca_nhap_theo_id_dong_log_khong_trung_giua_hai_lan_xuat():
    """Review 2026-12-04: xuat hai lan trong ngay khong duoc ra cung ma cho hai cau khac nhau."""
    a = to_case_rows([r(id=17, fallback_reason="low_confidence")], "2026-12-05")
    b = to_case_rows([r(id=42, fallback_reason="low_confidence")], "2026-12-05")
    assert a[0]["id"] == "L20261205-17" and b[0]["id"] == "L20261205-42"



def test_dem_luot_khung_hoang_tu_vet():
    """PLAN Dot 3 buoc C: dem so luot co khoi ho tro de xem lai (bo sot / bat nham) — khong xuat thanh ca nhap."""
    rows = [r(crisis=True), r(crisis=False), r()]          # fetch tach co crisis tu cot trace
    assert summarize(rows, tz=timezone.utc)["crisis"] == 1


# ---------------------------------------------------------------- 👍👎 (PLAN Dot 4 buoc C)
FB = [
    r(question="Điểm IT1?", rating="up"),
    r(question="Học phí IT2?", rating="down", reason="sai_thong_tin", comment="sai số [SĐT]"),
    r(question="Chỉ tiêu ME1?", rating="down", reason="thieu_thong_tin", comment=None),
    r(question="Điểm EE1?"),                                                      # khong gop y
]


def test_dem_gop_y_va_ly_do_bam_xuong():
    s = summarize(FB, tz=timezone.utc)
    assert (s["thumbs_up"], s["thumbs_down"]) == (1, 2)
    assert s["down_reasons"] == {"sai_thong_tin": 1, "thieu_thong_tin": 1}


def test_luot_bi_bam_xuong_thanh_ca_nhap_kem_ly_do_va_gop_y():
    picked = pick_cases(FB)
    assert [x["question"] for x in picked] == ["Học phí IT2?", "Chỉ tiêu ME1?"]
    case = to_case_rows(picked, "2026-12-08")[0]
    assert "👎 sai_thong_tin: sai số [SĐT]" in case["nguon_dap_an"]
