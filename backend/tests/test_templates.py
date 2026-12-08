"""B10 (PLAN - Dot 4 Trai nghiem, buoc A): cau "khong co du lieu / khong du tin cay" chi toi dung don vi."""

import pytest
from app.graph import templates as T


@pytest.mark.parametrize(("topic", "tools", "expect"), [
    ("hoc_vu", ["rag_search"], "dt@hust.edu.vn"),
    ("hoc_phi", ["tuition_fees"], "dt@hust.edu.vn"),                # anh chon (b) 2026-12-08
    ("ho_tro_tai_chinh", ["rag_search"], "ctsv@hust.edu.vn"),
    ("doi_song", ["rag_search"], "ctsv@hust.edu.vn"),
    ("tuyen_sinh", ["admission_scores"], "https://ts.hust.edu.vn"),
    ("nganh_chuong_trinh", ["program_info"], "https://ts.hust.edu.vn"),
    ("truong_khoa", ["university_info"], "https://ts.hust.edu.vn"),
    # Duong tat pick_choice khong goi Router: chon theo tool
    (None, ["tuition_fees"], "dt@hust.edu.vn"),
    (None, ["admission_scores"], "https://ts.hust.edu.vn"),
    (None, [], "https://ts.hust.edu.vn"),
])
def test_don_vi_lien_he_theo_chu_de(topic, tools, expect):
    assert expect in T.contact_for(topic, tools)["vi"]


def test_ban_dao_tao_khong_kem_so_dien_thoai():
    c = T.contact_for("hoc_vu", [])
    assert "024" not in c["vi"] and "024" not in c["en"]


def test_ngon_ngu_khac_in_lien_he_ca_hai_ban():
    text = T.render("low_confidence", "other", contact=T.contact_for("doi_song", []))
    assert "Ban Công tác sinh viên" in text and "Office of Student Affairs" in text


def test_tieng_anh_dung_ban_tieng_anh():
    text = T.render("not_found", "en", missing="x", available="", contact=T.contact_for("hoc_vu", []))
    assert "Office of Academic Affairs" in text and "Ban Đào tạo" not in text
