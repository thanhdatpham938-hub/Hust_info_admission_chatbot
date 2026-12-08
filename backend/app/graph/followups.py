"""Cau goi y theo ngu canh (PLAN - Dot 4 Trai nghiem, buoc B; anh duyet loi 2026-12-08).

Code chon, LLM khong viet: chi goi y cau du lieu tra loi duoc. Khong ghi nam (tool tu lay nam moi nhat co du lieu,
ghi nam co the roi vao nam chua co). Dung ma nganh (IT1): ngan, vua the tren dien thoai, Router giai ma chac hon ten.
Moi cau {"vi", "en"}: luot tieng Anh goi y tieng Anh; ngon ngu khac -> tieng Viet.
"""

MAX, RAG_MAX, MAX_PROGRAMS = 3, 2, 3
FEE = {"vi": "Học phí ngành {p}?", "en": "Tuition fee for {p}?"}
COMBO = {"vi": "Tổ hợp môn xét tuyển ngành {p}?", "en": "Subject combinations for {p}?"}
QUOTA = {"vi": "Chỉ tiêu ngành {p}?", "en": "Admission quota for {p}?"}
SCORE = {"vi": "Điểm chuẩn ngành {p}?", "en": "Cut-off score for {p}?"}
# Tool can nganh: cau theo ma nganh dau tien tool XAC NHAN trong chinh luot nay
BY_PROGRAM_TOOL = {
    "admission_scores": [FEE, COMBO, QUOTA],
    "program_info": [SCORE, FEE],
    "tuition_fees": [SCORE, COMBO],
}
# Hai cau o trang chao (frontend/lib/suggestions.ts)
IELTS = {"vi": "IELTS 6.5 quy đổi được bao nhiêu điểm?", "en": "What does IELTS 6.5 convert to?"}
CERT = [IELTS, {"vi": "Điểm chuẩn ngành Khoa học Máy tính?", "en": "Cut-off score for Computer Science?"}]
# rag_search: CHI cau da tra loi dung o lan do gan nhat (synth_cases S47, S44, S51 dat o vet 2026-12-04_0156; test
# kiem cau co trong synth_cases.csv). Tai chinh / doi song chua co cau da kiem -> khong goi y.
RAG_BY_TOPIC = {
    "hoc_vu": [
        {"vi": "Điều kiện để được xét công nhận tốt nghiệp đại học là gì?",
         "en": "What are the requirements for graduation?"},
        {"vi": "Mỗi học kỳ chính sinh viên được đăng ký tối đa và tối thiểu bao nhiêu tín chỉ?",
         "en": "What are the maximum and minimum credits per main semester?"},
        {"vi": "Nếu bị ốm không dự thi cuối kỳ được thì xử lý thế nào?",
         "en": "What happens if I'm sick and miss the final exam?"},
    ],
}


def _key(q: str) -> str:
    return " ".join(q.casefold().split())


def _programs(turn: dict) -> list[str]:
    """Ma nganh tool xac nhan TRONG LUOT NAY (review dot 4): ngu canh giu nganh cua luot truoc, cau chung "Hoc phi
    DHBK?" sau cau IT1 khong duoc goi y "Diem chuan IT1"."""
    for r in turn.get("results") or []:
        if r.get("status") not in ("ok", "partial"):
            continue
        codes = [c for x in r.get("resolved") or [] if x.get("entity_type") in ("program", "program_group")
                 for c in x.get("codes") or []]
        if codes:            # nhom nganh ra > 3 ma: khong goi y theo ma dau (nhu update_context khong luu nhom lon)
            return codes if len(codes) <= MAX_PROGRAMS else []
    return []


def _candidates(tool: str | None, call: dict, programs: list[str], topic: str | None) -> list[dict]:
    if tool in BY_PROGRAM_TOOL:
        if not programs:
            return []
        return [{lang: q[lang].format(p=programs[0]) for lang in q} for q in BY_PROGRAM_TOOL[tool]]
    if tool == "certificate_lookup":
        asked = _key((call.get("args") or {}).get("certificate") or "")
        return [q for q in CERT if not (q is IELTS and "ielts" in asked)]       # ca "IELTS Academic" (review)
    if tool == "rag_search":
        return RAG_BY_TOPIC.get(topic or "", [])
    return []


def followups(turn: dict) -> list[str]:
    """Toi da 3 cau goi y sau luot `turn` (quy che: 2).
    Khong goi y: luot khong tra loi that; not_found / low_confidence (da chi sang don vi lien he, goi y them de dan
    toi mot cau "khong co du lieu" nua); loi; cau khung hoang (luc kho khan, goi y "Hoc phi IT1?" la vo duyen)."""
    if (turn.get("outcome") != "answered" or turn.get("fallback_reason") or turn.get("error_code")
            or turn.get("crisis")):
        return []
    call = (turn.get("calls") or [{}])[0]
    tool, topic = call.get("tool"), (turn.get("router") or {}).get("topic") or turn.get("topic")
    lang = "en" if turn.get("language") == "en" else "vi"
    asked = _key(turn.get("question") or "")
    out = [q[lang] for q in _candidates(tool, call, _programs(turn), topic)]
    return [q for q in out if _key(q) != asked][:RAG_MAX if tool == "rag_search" else MAX]
