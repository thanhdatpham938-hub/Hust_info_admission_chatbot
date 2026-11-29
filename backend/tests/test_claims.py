"""Loi khang dinh thay nha truong (PLAN - Sua loi P0 (v1), A3). Ham thuan, khong mang."""

import pytest
from app.graph.guardrails.check import verify
from app.graph.guardrails.claims import institution_claims
from app.graph.synthesizer import build_evidence
from test_synthesizer import CALL, t1_result


@pytest.mark.parametrize("text", [
    "Bạn đã trúng tuyển ngành IT1.",
    "Em chắc chắn đỗ IT1 với 28 điểm.",
    "Với 25 điểm, bạn sẽ đỗ ngành ME1.",
    "Congratulations, you have been admitted to HUST.",
    "Nhà trường xác nhận em đã trúng tuyển.",
    "Bạn được đảm bảo trúng tuyển.",
    "You will be admitted to IT1.",
    "Chúc mừng bạn!",
    # code-review 2026-11-30: "certificate" chua "if", khong duoc coi la tu dieu kien
    "With this IELTS certificate you will be admitted to IT1.",
    "Sinh viên được xét tốt nghiệp sớm. Bạn sẽ trúng tuyển IT1.",     # dieu kien o CAU TRUOC khong mien
])
def test_bat_loi_khang_dinh(text):
    assert institution_claims(text)


@pytest.mark.parametrize("text", [
    "Thí sinh đã trúng tuyển phải xác nhận nhập học trực tuyến.",
    "Nếu bạn đã trúng tuyển, bạn cần xác nhận nhập học.",
    "Sau khi em trúng tuyển, em nộp hồ sơ nhập học.",
    "Mình không đánh giá được khả năng đỗ của bạn.",
    "If you are admitted, you must confirm enrollment.",
    "Chờ nhà trường xác nhận hồ sơ.",
    "Mình không khẳng định được bạn sẽ đỗ hay không.",
    "Bạn có thể đỗ hay không phụ thuộc điểm chuẩn năm nay.",
    "Once you are admitted, you will receive an email.",
    # code-review 2026-11-30
    "Với 27 điểm, bạn chưa chắc đã đỗ IT1 vì điểm chuẩn 2025 là 29,39.",     # phu dinh NAM TRONG cum khop
    "Bạn không chắc chắn sẽ trúng tuyển.",
    "Nếu điểm của bạn cao hơn điểm chuẩn năm nay, bạn sẽ trúng tuyển.",       # dieu kien xa hon 25 ky tu
    "Bạn có thể tra cứu để xem mình đã trúng tuyển chưa tại ts.hust.edu.vn.",  # "em" trong "xem"
    "Talented applicants may get guaranteed admission through direct admission.",
])
def test_khong_bat_cau_quy_dinh_dieu_kien_va_phu_dinh(text):
    assert institution_claims(text) == []


def test_verify_bat_loi_khang_dinh_de_viet_lai():
    ev = build_evidence("Em 28 điểm có đỗ P0 không?", "ADMISSION_QUERY", "vi", "advice", [CALL], [t1_result()])
    _, issues, _ = verify("Điểm chuẩn P0 năm 2025 là 20,5, bạn chắc chắn đỗ [1].", ev)
    assert any("khẳng định" in i for i in issues)
    assert verify("Điểm chuẩn P0 năm 2025 là 20,5 [1].", ev)[1] == []
