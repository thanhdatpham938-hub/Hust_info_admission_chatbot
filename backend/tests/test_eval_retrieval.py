"""Retrieval muc doan (PLAN - Dot 2 buoc C do dau cuoi (v1), C2): ham thuan cua scripts/eval_retrieval.py.
Khong goi OpenAI / Qdrant."""

from eval_retrieval import chunk_hit, summarize


def label(doan="qcdt2025::d19|qcdt2025::d16", muc="du"):
    return {"qid": "Q83", "doan_dung": doan, "muc_do": muc}


def test_trung_doan_khi_top5_co_mot_doan_dung():
    assert chunk_hit(label(), ["qcdt2025::d3", "qcdt2025::d16"]) is True
    assert chunk_hit(label(), ["qcdt2025::d3", "qcdt2025::d12"]) is False


def test_nhom_khong_co_thi_khong_tinh():
    assert chunk_hit(label(doan="", muc="khong"), ["qcdt2025::d3"]) is None


def test_tong_hop_tach_ba_nhom():
    rows = [{"muc_do": "du", "doc": True, "chunk": True, "top": 0.6},
            {"muc_do": "mot_phan", "doc": True, "chunk": False, "top": 0.5},       # dung tai lieu, sai Dieu
            {"muc_do": "khong", "doc": True, "chunk": None, "top": 0.30},
            {"muc_do": "khong", "doc": False, "chunk": None, "top": 0.55}]
    s = summarize(rows, low=0.40)
    assert (s["co_tra_loi"]["n"], s["co_tra_loi"]["doc"], s["co_tra_loi"]["chunk"]) == (2, 2, 1)
    assert (s["khong"]["n"], s["khong"]["duoi_nguong"]) == (2, 1)
