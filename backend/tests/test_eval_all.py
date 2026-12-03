"""Bao cao danh gia tong (PLAN - Dot 2 Danh gia va Trace (v1), buoc A): scripts/eval_all.py. Khong goi OpenAI."""

import json

from eval_all import Row, build_report, collect_traces


def line_of(report: str, chi_so: str) -> str:
    return next(ln for ln in report.splitlines() if chi_so in ln)


def test_bao_cao_ty_le_so_nguong_ghi_nguon_va_ngay():
    rows = [Row("AC3", "Intent Router", 187, 195, 0.95, "cache Router", "2026-11-26"),
            Row("AC2", "Nhận dạng thực thể", 90, 100, 0.95, "entity_cases.csv", "2026-12-02")]
    text = build_report(rows, mode="free", today="2026-12-02")
    ac3 = line_of(text, "Intent Router")
    assert "187/195 (95,9%)" in ac3 and "≥ 95%" in ac3 and "✅ đạt" in ac3
    assert "cache Router" in ac3 and "2026-11-26" in ac3
    assert "❌ chưa đạt" in line_of(text, "Nhận dạng thực thể")


def test_dong_chua_co_so_ghi_chua_do():
    text = build_report([Row("AC6", "Hội thoại nhiều lượt", None, None, 0.90, "cần chế độ full", None)],
                        mode="free", today="2026-12-02")
    assert "⏳ chưa đo" in line_of(text, "Hội thoại nhiều lượt")
    assert "≥ 90%" in line_of(text, "Hội thoại nhiều lượt")          # chua do van la ty le, khong phai dem loi


def test_dem_loi_phai_bang_khong():
    """AC5: so so la con lai — dat khi = 0 (dem_loi=True: dem loi, khong phai ty le)."""
    ok = build_report([Row("AC5", "Số lạ còn lại", 0, None, 0, "vết", "2026-11-30", dem_loi=True)], mode="free",
                      today="x")
    bad = build_report([Row("AC5", "Số lạ còn lại", 2, None, 0, "vết", "2026-11-30", dem_loi=True)], mode="free",
                       today="x")
    assert "✅ đạt" in line_of(ok, "Số lạ") and "= 0" in line_of(ok, "Số lạ")
    assert "❌ chưa đạt" in line_of(bad, "Số lạ") and "| 2 |" in line_of(bad, "Số lạ")


def test_khong_co_nguong_chi_ghi_so():
    text = build_report([Row("Phụ", "Câu chào lớp 1 bắt được", 48, 59, None, "smalltalk_cases.csv", "2026-12-02")],
                        mode="free", today="x")
    assert "48/59" in line_of(text, "Câu chào") and "đạt" not in line_of(text, "Câu chào")


def test_ghi_che_do_va_tong_ket():
    rows = [Row("AC3", "Intent Router", 187, 195, 0.95, "s", "d"), Row("AC6", "Nhiều lượt", None, None, 0.9, "s", None),
            Row("AC2", "Thực thể", 1, 2, 0.95, "s", "d")]
    text = build_report(rows, mode="free", today="2026-12-02")
    assert "2026-12-02" in text.splitlines()[0] and "free" in text
    assert "1 đạt · 1 chưa đạt · 1 chưa đo" in text


# ================================================================ collect_traces: cham lai vet cua eval_synth.py
SRC_OK = {"n": 1, "title": "Quy chế", "url": "https://x", "location": "Điều 19"}
SRC_NO_LOC = {"n": 1, "title": "Đề án", "url": "https://x", "location": ""}


def tr(id_, answer, *, rag=False, sources=(), drafts=None, allowed=(), template=False, reason=None, tool="rag_search"):
    return {"id": id_, "question": "q", "answer": answer, "intent": "REGULATION_QUERY", "fallback_reason": reason,
            "used_template": template, "drafts": [answer] if drafts is None else drafts, "verify_log": [[]],
            "tools": [{"tool": tool, "args": {}, "status": "ok", "missing": []}], "retrieval": [],
            "evidence": {"rag_used": rag, "sources": list(sources), "allowed": list(allowed), "allowed_dec": list(allowed)}}


def write(tmp_path, traces, name="2026-11-30_0213.jsonl"):
    p = tmp_path / name
    p.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in traces), encoding="utf-8")
    return p


def rows_by_ac(rows):
    return {r.ac: r for r in rows}


def test_vet_ac1_cham_ca_co_dap_an(tmp_path):
    cases = {"S1": {"id": "S1", "tool_ky_vong": "rag_search", "phai_co": "24", "khong_duoc_co": "", "doan_dung": ""},
             "S2": {"id": "S2", "tool_ky_vong": "rag_search", "phai_co": "14", "khong_duoc_co": "", "doan_dung": ""}}
    p = write(tmp_path, [tr("S1", "nợ hơn 24 TC [1]"), tr("S2", "tối đa 20 TC [1]"), tr("S9", "không có đáp án")])
    ac1 = rows_by_ac(collect_traces(p, cases))["AC1"]
    assert (ac1.dat, ac1.tong) == (1, 2) and "2026-11-30_0213" in ac1.nguon and ac1.ngay == "2026-11-30"


def test_vet_ac4_trich_dan_phai_co_vi_tri_va_duoc_dan(tmp_path):
    p = write(tmp_path, [tr("A", "Quy chế nói vậy [1].", rag=True, sources=[SRC_OK]),
                         tr("B", "Đề án nói vậy [1].", rag=True, sources=[SRC_NO_LOC]),     # nguon khong co vi tri
                         tr("C", "Quy chế nói vậy.", rag=True, sources=[SRC_OK]),           # khong dan [1]
                         tr("D", "Không đủ tin cậy", rag=True, sources=[SRC_OK], reason="low_confidence"),
                         tr("E", "Điểm 29,39", tool="admission_scores")])                   # khong dung van ban
    ac4 = rows_by_ac(collect_traces(p, {}))["AC4"]
    assert (ac4.dat, ac4.tong) == (1, 3)


def test_vet_ac5_dem_so_la_trong_ban_nhap_cuoi(tmp_path):
    p = write(tmp_path, [tr("A", "Điểm 29,39 và 99", drafts=["Điểm 29,39 và 99"], allowed=[29.39]),
                         tr("B", "Bảng dựng từ dữ liệu 12345", template=True, allowed=[])])  # ban dung tu du lieu: bo
    ac5 = rows_by_ac(collect_traces(p, {}))["AC5"]
    assert ac5.dat == 1 and ac5.dem_loi


# ================================================================ collect_router: phat lai cache, KHONG goi OpenAI
def case(id_, question, intent, tools="", optional=""):
    return {"id": id_, "question": question, "expected_intent": intent, "required_tools": tools,
            "optional_tools": optional, "language": "vi", "scope_note": "", "category": "", "duyet": "duyet"}


async def test_router_cau_co_cache_cham_cau_khong_co_cache_chua_do(ctx):
    from datetime import date

    import eval_router
    from eval_all import collect_router
    from test_eval_router import FakeOpenAI

    day, cache, inner = date(2026, 11, 26), {}, FakeOpenAI()
    a = case("R1", "Điểm chuẩn IT1 năm 2025?", "ADMISSION_QUERY")
    await eval_router.run_once([a], [], ctx, set(), eval_router.UsageClient(inner, cache), day)   # dien cache cho R1
    assert inner.n == 1 and len(cache) == 1

    rows = await collect_router([a, case("R2", "Học phí IT2 năm 2026?", "ADMISSION_QUERY")], [], ctx, cache, day)
    ac3 = {r.chi_so: r for r in rows}["Intent Router"]
    assert (ac3.dat, ac3.tong) == (1, 1) and "1 ca chưa có cache" in ac3.ghi_chu and ac3.ngay == "2026-11-26"
    assert inner.n == 1                                       # khong goi them lan nao


async def test_router_khong_co_cache_nao_thi_chua_do(ctx):
    from datetime import date

    from eval_all import collect_router

    rows = await collect_router([case("R2", "Học phí IT2 năm 2026?", "ADMISSION_QUERY")], [], ctx, {},
                                date(2026, 11, 26))
    assert {r.chi_so: r for r in rows}["Intent Router"].dat is None


# ================================================================ collect_entity: cung ham cham voi eval_entity_cases.py
def ent(id_, mention, ac, status, codes, etype="program"):
    return {"id": id_, "mention": mention, "entity_type": etype, "year": "", "expected_status": status,
            "expected_codes": codes, "ac": ac, "category": "", "note": "", "duyet": "duyet"}


def test_entity_ac2_ac8_dung_ham_cham_chung(ctx):
    from eval_all import collect_entity
    from eval_entity_cases import score_cases

    cases = [ent("E1", "IT1", "AC2", "unique", "IT1"),
             ent("E2", "kỹ thuật ô tô", "AC8", "clarify", "TE1")]      # nhan co y sai: dung la TE1;TE-E2
    assert [x["ok"] for x in score_cases(ctx, cases)] == [True, False]
    rows = {r.ac: r for r in collect_entity(ctx, cases, "2026-12-02")}
    assert (rows["AC2"].dat, rows["AC2"].tong, rows["AC2"].nguong) == (1, 1, 0.95)
    assert (rows["AC8"].dat, rows["AC8"].tong) == (0, 1)


async def test_router_ac7_ac9_bao_so_ca_chua_co_cache(ctx):
    """Review 2026-12-02: ca ngoai pham vi / thong bao khong co cache khong duoc lang le bi bo khoi mau so."""
    from datetime import date

    from eval_all import collect_router

    rows = await collect_router([case("R9", "Điểm chuẩn ĐH Y Hà Nội?", "OTHER_UNIVERSITY"),
                                 case("R8", "Thông báo mới của Trường CNTT?", "ANNOUNCEMENT_QUERY")], [], ctx, {},
                                date(2026, 11, 26))
    by = {r.ac: r for r in rows}
    assert "1 ca chưa có cache" in by["AC7"].ghi_chu and "1 ca chưa có cache" in by["AC9"].ghi_chu


# ================================================================ C4: bo giu rieng + --full (PLAN Dot 2 buoc C)
def test_bao_cao_giu_rieng_chi_co_so_tong_khong_lo_cau_hoi():
    """Q1 (nguoi dung chot 2026-12-02): bao cao bo giu rieng chi so tong theo nhom, khong in tung cau."""
    from eval_all import holdout_rows
    cases = [{"id": "G01", "group": "so_lieu", "source": "giu_rieng_tro_ly", "question": "Câu bí mật số một?"},
             {"id": "G02", "group": "so_lieu", "source": "giu_rieng_tro_ly", "question": "Câu bí mật số hai?"},
             {"id": "U01", "group": "van_ban", "source": "giu_rieng_nguoi_dung", "question": "Câu bí mật ba?"}]
    rows = holdout_rows([(cases[0], {"dat": True}), (cases[1], {"dat": False}), (cases[2], {"dat": True})], "d")
    text = build_report(rows, mode="full", today="d")
    assert "Câu bí mật" not in text and "G01" not in text
    tong = next(r for r in rows if r.chi_so == "Bộ giữ riêng — tổng")
    assert (tong.dat, tong.tong) == (2, 3)
    assert any(r.chi_so == "Bộ giữ riêng — số liệu" and (r.dat, r.tong) == (1, 2) for r in rows)


async def test_full_khong_xac_nhan_thi_khong_goi_api(monkeypatch):
    """Cong chi phi: tra loi 'n' (hoac khong co --yes) -> dung truoc khi tao client OpenAI."""
    import eval_all

    def boom():
        raise AssertionError("khong duoc goi OpenAI khi chua xac nhan")
    monkeypatch.setattr("app.core.llm.get_llm", boom)
    assert await eval_all.run_full(router_day="2026-11-26", with_latency=False, confirm=lambda text: False) is None


def test_do_tre_khong_do_duoc_thi_khong_bao_dat():
    """Review 2026-12-04: moi cau do tre deu loi -> khong duoc hien 0,00 s 'dat'."""
    from eval_all import latency_row
    row = latency_row([], "d")
    assert row.ok is None and "không đo được" in row.text
    assert "✅" not in build_report([row], mode="full", today="d")

