"""Cau goi y theo ngu canh (PLAN - Dot 4 Trai nghiem, buoc B; anh duyet loi 2026-12-08)."""

import csv
from pathlib import Path

import pytest
from app.graph.followups import RAG_BY_TOPIC, followups


def turn(tool="admission_scores", question="Điểm chuẩn IT1 năm 2025?", topic="tuyen_sinh", programs=("IT1",),
         **kw) -> dict:
    """programs: ma nganh tool XAC NHAN trong luot nay (ToolResult.resolved)."""
    t = {"question": question, "language": "vi", "outcome": "answered", "fallback_reason": None, "error_code": None,
         "router": {"topic": topic}, "calls": [{"tool": tool, "args": {}}] if tool else [],
         "results": [{"status": "ok", "resolved": [{"entity_type": "program", "codes": list(programs)}]
                      if programs else []}]}
    return {**t, **kw}


def test_sau_diem_chuan_goi_y_hoc_phi_to_hop_chi_tieu():
    assert followups(turn()) == ["Học phí ngành IT1?", "Tổ hợp môn xét tuyển ngành IT1?", "Chỉ tiêu ngành IT1?"]


@pytest.mark.parametrize(("tool", "expect"), [
    ("program_info", ["Điểm chuẩn ngành IT1?", "Học phí ngành IT1?"]),
    ("tuition_fees", ["Điểm chuẩn ngành IT1?", "Tổ hợp môn xét tuyển ngành IT1?"]),
])
def test_goi_y_theo_tool_co_nganh(tool, expect):
    assert followups(turn(tool=tool)) == expect


def test_hoc_phi_khong_gan_nganh_thi_khong_goi_y():
    assert followups(turn(tool="tuition_fees", programs=())) == []


def test_chung_chi_khac_ielts_goi_y_ielts():
    t = turn(tool="certificate_lookup", calls=[{"tool": "certificate_lookup", "args": {"certificate": "TOEIC"}}])
    assert followups(t) == ["IELTS 6.5 quy đổi được bao nhiêu điểm?", "Điểm chuẩn ngành Khoa học Máy tính?"]


def test_vua_hoi_ielts_thi_khong_goi_y_lai_ielts():
    t = turn(tool="certificate_lookup", calls=[{"tool": "certificate_lookup", "args": {"certificate": "ielts"}}])
    assert followups(t) == ["Điểm chuẩn ngành Khoa học Máy tính?"]


def test_quy_che_hoc_vu_goi_y_hai_cau_co_dinh():
    out = followups(turn(tool="rag_search", topic="hoc_vu", question="Khi nào bị cảnh báo học tập?"))
    assert out == ["Điều kiện để được xét công nhận tốt nghiệp đại học là gì?",
                   "Mỗi học kỳ chính sinh viên được đăng ký tối đa và tối thiểu bao nhiêu tín chỉ?"]


def test_quy_che_vua_hoi_cau_goi_y_thi_lay_cau_ke_tiep():
    q = "Điều kiện để được xét công nhận tốt nghiệp đại học là gì?"
    assert followups(turn(tool="rag_search", topic="hoc_vu", question=q)) == [
        "Mỗi học kỳ chính sinh viên được đăng ký tối đa và tối thiểu bao nhiêu tín chỉ?",
        "Nếu bị ốm không dự thi cuối kỳ được thì xử lý thế nào?"]


@pytest.mark.parametrize("topic", ["ho_tro_tai_chinh", "doi_song", "tuyen_sinh"])
def test_quy_che_chu_de_chua_co_cau_da_kiem_thi_khong_goi_y(topic):
    assert followups(turn(tool="rag_search", topic=topic)) == []


def test_cau_quy_che_co_dinh_deu_la_cau_da_dat_trong_synth_cases():
    """Chi goi y cau da tra loi dung o lan do gan nhat (S44, S47, S51 dat o vet 2026-12-04_0156)."""
    rows = csv.DictReader((Path(__file__).parent / "eval" / "synth_cases.csv").open(encoding="utf-8-sig"))
    asked = {r["question"] for r in rows}
    assert all(q["vi"] in asked for qs in RAG_BY_TOPIC.values() for q in qs)


def test_tieng_anh_goi_y_tieng_anh():
    assert followups(turn(language="en", question="IT1 cut-off 2025?")) == [
        "Tuition fee for IT1?", "Subject combinations for IT1?", "Admission quota for IT1?"]


def test_tieng_anh_quy_che_dung_ban_dich():
    out = followups(turn(tool="rag_search", topic="hoc_vu", language="en"))
    assert out == ["What are the requirements for graduation?",
                   "What are the maximum and minimum credits per main semester?"]


def test_ngon_ngu_khac_goi_y_tieng_viet():
    assert followups(turn(language="other"))[0] == "Học phí ngành IT1?"


def test_review_luot_khong_xac_nhan_nganh_khong_goi_y_theo_nganh_luot_truoc():
    """Luot 1 hoi IT1, luot 2 "Hoc phi DHBK nam 2025?" chung: ngu canh van giu IT1 nhung KHONG goi y "Diem chuan IT1"."""
    assert followups(turn(tool="tuition_fees", question="Học phí ĐHBK năm 2025?", programs=())) == []


def test_bo_cau_trung_cau_vua_hoi():
    assert "Học phí ngành IT1?" not in followups(turn(question="học phí ngành IT1?"))


@pytest.mark.parametrize("kw", [
    {"outcome": "clarify"}, {"outcome": "refused"}, {"outcome": "cancel"},
    {"fallback_reason": "not_found"}, {"fallback_reason": "low_confidence"},       # da chi sang don vi lien he
    {"fallback_reason": "method_not_recognized"},
    {"error_code": "LLM_ERROR"},
    {"crisis": True},                                                              # luc kho khan: khong goi y hoc phi
])
def test_khong_goi_y(kw):
    assert followups(turn(**kw)) == []


@pytest.mark.parametrize("tool", ["list_programs", "university_info", None])
def test_tool_chua_co_cau_tiep_theo_chac_chan(tool):
    assert followups(turn(tool=tool)) == []


def test_nhom_nganh_nhieu_hon_3_ma_khong_goi_y_theo_ma_dau():
    assert followups(turn(tool="tuition_fees", programs=[f"P{i}" for i in range(10)])) == []


@pytest.mark.parametrize("cert", ["IELTS Academic", "ielts 6.5"])
def test_review_bien_the_ielts_khong_goi_y_lai_ielts(cert):
    t = turn(tool="certificate_lookup", calls=[{"tool": "certificate_lookup", "args": {"certificate": cert}}])
    assert followups(t) == ["Điểm chuẩn ngành Khoa học Máy tính?"]
