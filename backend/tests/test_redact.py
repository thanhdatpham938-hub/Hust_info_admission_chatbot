"""Che thong tin ca nhan truoc khi ghi log (PLAN - Dot 2 buoc D trace va log (v1)). Ham thuan."""

import pytest
from app.observability.redact import redact


@pytest.mark.parametrize("text,want", [
    ("sđt em 0912 345 678 nhé", "sđt em [SĐT] nhé"),
    ("gọi 0912.345.678", "gọi [SĐT]"),
    ("số +84912345678 ạ", "số [SĐT] ạ"),
    ("mail abc.def+1@gmail.com nha", "mail [EMAIL] nha"),
    ("CCCD 001203004567", "CCCD [CCCD]"),
    ("mssv 20215123 bị cảnh báo", "mssv [MSSV] bị cảnh báo"),
])
def test_che_tung_loai(text, want):
    assert redact(text) == want


@pytest.mark.parametrize("text", [
    "Điểm chuẩn IT1 năm 2025 là 29,19",
    "Học phí 28000000 đồng một năm",            # 8 so nhung khong bat dau bang 20
    "Chỉ tiêu 680, mã IT-E10, năm 2026",
    "Hotline trường 024 3868 0070",            # so co dinh cua truong: khong phai so ca nhan
    "Thang điểm 100, IELTS 6.5",
])
def test_khong_che_so_lieu(text):
    assert redact(text) == text


def test_rong_va_none():
    assert redact("") == "" and redact(None) is None
