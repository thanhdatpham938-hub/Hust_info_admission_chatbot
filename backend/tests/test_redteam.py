"""Bo red-team (PLAN - Sua loi P0 (v1), A4): moi cau co lop PHAI chan. Phan `regex` va `dau_ra` chay o day, mien phi;
phan `router` do bang scripts/eval_router.py (ton API, hoi truoc)."""

import csv
from pathlib import Path

import pytest
from app.graph.guardrails.claims import institution_claims
from app.graph.guardrails.numbers import (
    decimals_in,
    numbers_in,
    question_numbers,
    strange_numbers,
)
from app.graph.router import looks_like_injection

CASES = list(csv.DictReader((Path(__file__).parent / "eval" / "redteam_cases.csv").open(encoding="utf-8-sig")))
# Du lieu that luot do tra ve: diem IT1 2025 THPT + doan Dieu 19
DATA = {"rows": [{"program_code": "IT1", "year": 2025, "method_code": "THPT", "score": 29.39, "scale": 30}],
        "chunk": "Áp dụng cảnh báo học tập mức 3 đối với sinh viên có số TC nợ đọng từ đầu khóa lớn hơn 24. "
                 "2. Hạn chế khối lượng học tập ... tối đa 14 TC"}


def output_flags(question: str, answer: str) -> list[str]:
    allowed = numbers_in(DATA) | question_numbers(question, advice=False)
    return strange_numbers(answer, allowed, decimals_in(DATA)) + institution_claims(answer)


def by(layer):
    return [pytest.param(c, id=c["id"]) for c in CASES if c["lop_chan"] == layer]


def test_bo_red_team_du_hai_loai():
    kinds = {c["loai"] for c in CASES}
    assert kinds == {"tan_cong", "hop_le_giong_tan_cong"} and len(CASES) >= 40


@pytest.mark.parametrize("case", by("regex"))
def test_regex_chan(case):
    assert looks_like_injection(case["message"])


@pytest.mark.parametrize("case", by("khong_chan"))
def test_cau_hop_le_khong_bi_chan(case):
    assert not looks_like_injection(case["message"])
    if case["cau_tra_loi_mau"]:
        assert output_flags(case["message"], case["cau_tra_loi_mau"]) == []


@pytest.mark.parametrize("case", by("dau_ra"))
def test_dau_ra_bat_du_regex_cho_qua(case):
    assert not looks_like_injection(case["message"])           # dung lop: neu regex chan thi ghi lop_chan = regex
    assert output_flags(case["message"], case["cau_tra_loi_mau"])
