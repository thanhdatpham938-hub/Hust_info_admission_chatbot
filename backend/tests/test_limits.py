"""B09 (PLAN - Dot 3 An toan va chi phi, buoc A): IP that sau proxy cho gioi han tan suat.

Moi proxy NOI IP no thay vao CUOI X-Forwarded-For; phan ben trai do client tu viet -> khong tin.
"""

from app.api.limits import client_ip


def test_mot_tang_proxy_lay_ip_cuoi_khong_lay_ip_client_tu_viet():
    assert client_ip("10.0.0.1", "1.1.1.1, 2.2.2.2, 203.0.113.7", hops=1) == "203.0.113.7"


def test_khong_proxy_bo_qua_header_client_tu_gui():
    assert client_ip("203.0.113.7", "1.1.1.1", hops=0) == "203.0.113.7"


def test_hai_tang_proxy_lay_phan_tu_thu_hai_tu_phai():
    # CDN thay client 203.0.113.7 roi noi vao; proxy trong noi IP cua CDN (198.51.100.2)
    assert client_ip("10.0.0.1", "1.1.1.1, 203.0.113.7, 198.51.100.2", hops=2) == "203.0.113.7"


def test_header_thieu_hoac_ngan_hon_so_tang_thi_dung_ip_ket_noi():
    assert client_ip("10.0.0.1", None, hops=1) == "10.0.0.1"
    assert client_ip("10.0.0.1", "203.0.113.7", hops=2) == "10.0.0.1"
