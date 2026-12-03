"""Cham tung luot hoi thoai nhieu luot (PLAN - Dot 2 buoc C do dau cuoi (v1), C1): scripts/eval_multiturn.py.
Vet gia, khong goi OpenAI."""

import pytest
from eval_multiturn import parse_params, score_turn


def row(tool="admission_scores", params="programs=IT1;years=2025", phai="29,19", khong=""):
    return {"hoi_thoai": "H01", "luot": "2", "cau": "Thế còn 2025?", "tool_ky_vong": tool,
            "tham_so_ky_vong": params, "phai_co": phai, "khong_duoc_co": khong}


def trace(tools=None, answer="Điểm chuẩn IT1 năm 2025 là 29,19 [1]."):
    if tools is None:
        tools = [{"tool": "admission_scores", "args": {"programs": ["IT1"], "years": [2025], "methods": []},
                  "status": "ok", "missing": [], "resolved": [{"entity_type": "program", "codes": ["IT1"]}]}]
    return {"tools": tools, "retrieval": [], "answer": answer, "verify_log": [[]]}


def call(tool="admission_scores", programs=("IT1",), years=(2025,), resolved=("IT1",), methods=(), mcodes=()):
    res = [{"entity_type": "program", "codes": list(resolved)}] if resolved else []
    if mcodes:
        res.append({"entity_type": "method", "codes": list(mcodes)})
    return {"tool": tool, "args": {"programs": list(programs), "years": list(years), "methods": list(methods)},
            "status": "ok", "missing": [], "resolved": res}


def test_doc_tham_so():
    assert parse_params("programs=IT1+IT2;years=2025") == {"programs": {"IT1", "IT2"}, "years": {"2025"}}
    assert parse_params("programs=IT1;years=") == {"programs": {"IT1"}, "years": set()}
    assert parse_params("") == {}


def test_dung_het():
    r = score_turn(row(), trace())
    assert r["dat"] and r["loi"] == []


def test_sai_tool():
    r = score_turn(row(tool="tuition_fees"), trace())
    assert not r["dat"] and "tool" in r["loi"][0]


def test_gach_ngang_la_khong_duoc_goi_tool():
    assert score_turn(row(tool="-", params="", phai=""), trace(tools=[]))["dat"]
    r = score_turn(row(tool="-", params="", phai=""), trace())
    assert not r["dat"] and "không được gọi tool" in r["loi"][0]


def test_nam_trong_la_phai_trong():
    """C3: khac tool chi mang nganh — mang nam 2025 sang hoc phi la sai."""
    r = score_turn(row(tool="tuition_fees", params="programs=IT1;years=", phai=""),
                   trace(tools=[call(tool="tuition_fees")]))
    assert not r["dat"] and "years" in r["loi"][0]


def test_nganh_so_qua_ma_da_nhan_dang_khi_router_dien_ten():
    t = trace(tools=[call(programs=("Kỹ thuật máy tính",), resolved=("IT2",))])
    assert score_turn(row(params="programs=IT2;years=2025", phai=""), t)["dat"]


def test_phuong_thuc_so_qua_ma_da_nhan_dang():
    t = trace(tools=[call(methods=("đánh giá tư duy",), mcodes=("DGTD",))])
    assert score_turn(row(params="programs=IT1;years=2025;methods=DGTD", phai=""), t)["dat"]


def test_thieu_y_trong_cau_tra_loi():
    r = score_turn(row(phai="29,19;;28,53"), trace())
    assert not r["dat"] and "thiếu" in r["loi"][0]


@pytest.mark.parametrize("params", ["programs=IT1+IT2;years=2025", "programs=IT1;years=2024"])
def test_tham_so_lech(params):
    assert not score_turn(row(params=params, phai=""), trace())["dat"]
