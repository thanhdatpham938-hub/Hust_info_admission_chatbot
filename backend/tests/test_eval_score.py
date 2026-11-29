"""Cham theo chang (PLAN - Sua loi P0 (v1), buoc 1): scripts/eval_score.py. Vet gia, khong goi OpenAI."""

import pytest
from eval_score import score_case

CASE = {"id": "S12", "tool_ky_vong": "rag_search", "doan_dung": "qcdt2025::d19|qcdt2025::d19b",
        "phai_co": "tín chỉ;;24", "khong_duoc_co": "thấp hơn 2,0|CPA từ 2,0"}


def trace(**kw):
    base = {"tools": [{"tool": "rag_search", "args": {}, "status": "ok", "missing": []}],
            "retrieval": [[{"chunk_id": "qcdt2025::d12"}, {"chunk_id": "qcdt2025::d19"}]],
            "answer": "Quy chế xét theo số Tín chỉ không đạt; nợ đọng lớn hơn 24 TC là mức 3 [1].",
            "verify_log": [[]]}
    return {**base, **kw}


def test_dung_het():
    r = score_case(CASE, trace())
    assert r["chang_sai"] is None and r["dat"]


@pytest.mark.parametrize("kw,chang", [
    ({"tools": [{"tool": "admission_scores", "args": {}, "status": "ok", "missing": []}]}, "router"),
    ({"tools": [{"tool": "rag_search", "args": {}, "status": "error", "missing": []}]}, "tool"),
    ({"retrieval": [[{"chunk_id": "qcdt2025::d12"}]]}, "retrieval"),
    ({"answer": "Quy chế xét theo tín chỉ [1]."}, "answer"),                                 # thieu nhom "24"
    ({"answer": "Tín chỉ nợ hơn 24; CPA không được thấp hơn 2,0 [1]."}, "answer"),          # co cum cam
])
def test_bao_chang_sai_dau_tien(kw, chang):
    assert score_case(CASE, trace(**kw))["chang_sai"] == chang


def test_cot_trong_thi_bo_qua_chang_do():
    """Ca so lieu khong co doan van ban: khong cham retrieval."""
    case = {**CASE, "tool_ky_vong": "admission_scores", "doan_dung": "", "phai_co": "59,16", "khong_duoc_co": ""}
    t = trace(tools=[{"tool": "admission_scores", "args": {}, "status": "ok", "missing": []}], retrieval=[],
              answer="Điểm chuẩn diện 1.3 năm 2025 là 59,16.")
    assert score_case(case, t)["chang_sai"] is None


def test_verify_bat_duoc_va_loi_chay():
    r = score_case(CASE, trace(answer="Tín chỉ, 24, CPA thấp hơn 2,0.", verify_log=[["Các số sau KHÔNG có ..."], []]))
    assert r["chang_sai"] == "answer" and r["verify_bat_duoc"] is True
    assert score_case(CASE, {"error": "TimeoutError"})["chang_sai"] == "loi_chay"
