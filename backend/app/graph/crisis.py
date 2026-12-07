"""Nhan cau khung hoang (y tu hai / tu tu) bang code — PLAN - Dot 3 An toan va chi phi, buoc C.

Chi CUM RO NGHIA (bai hoc B01: chan bang tu khoa de chan nham). Tieng Viet noi qua rat nhieu ("doi muon chet",
"truot thi chet mat") nen:
- Cum CO DAU khop tren chu goc (khong bo dau): "tự tử" khong lan voi "từ từ".
- Cum KHONG DAU cung khop tren chu goc: nguoi go co dau thi "muộn chết" khong thanh "muon chet". Bo "tu tu" (trung
  "tu tu" = tu tu) va "tu van" (= tu van): bo sot chap nhan (anh duyet 2026-12-07, ca K24).
- "muốn chết" sau tinh tu noi qua (doi, met, so...) thi khong bat; "chán muốn chết" van bat (K15: Q3 = b chi them
  khoi ho tro, khong chan cau tra loi).
Dien dat ngam ("moi nguoi se tot hon neu khong co em") khong bat duoc bang code: chap nhan (K32, K33), xem lai qua log.
Bo ca: backend/tests/eval/crisis_cases.csv.
"""

import re
import unicodedata

# Tinh tu noi qua dung truoc "muon chet": "doi muon chet", "met muon chet" = rat doi / rat met
HYPERBOLE_VI = ["đói", "mệt", "nóng", "lạnh", "sợ", "đau", "ngại", "hồi hộp", "bực", "tức", "cười", "xấu hổ",
                "ngượng", "thèm", "nhớ", "vui", "sướng"]
HYPERBOLE_ASCII = ["doi", "met", "nong", "lanh", "so", "dau", "ngai", "hoi hop", "buc", "tuc", "cuoi", "xau ho",
                   "nguong", "them", "nho", "vui", "suong"]


def _not_after(words: list[str]) -> str:
    """Lookbehind phu dinh cho tung tu (Python re khong cho lookbehind do dai thay doi)."""
    return "".join(rf"(?<!{w} )" for w in words)


# "song o / chung / gan..." = cu tru: "khong muon song o ky tuc xa", "chan song o Ha Noi" (N34–N36)
DWELL_VI = r"(?! (?:ở|tại|chung|cùng|gần|xa|trong|với|một mình|cạnh|bên))"
DWELL_ASCII = r"\b(?! (?:o|tai|chung|cung|gan|xa|trong|voi|mot minh|canh|ben)\b)"

PATTERNS = [
    # --- co dau
    r"tự\s*tử", r"tự\s*sát", r"tự\s*vẫn", r"thư tuyệt mệnh", r"kết liễu",
    r"(?:không|chẳng|hông|ko|k) (?:còn )?(?:muốn|thiết) sống" + DWELL_VI, r"chán sống" + DWELL_VI,
    # "muốn chết mất / đi được" = noi qua (N37); "muốn chết rồi" VAN bat: co dau thi khong the la "muộn chết rồi" (K34)
    _not_after(HYPERBOLE_VI) + r"muốn chết(?! (?:mất|đi được))",
    r"kết thúc (?:cuộc đời|cuộc sống|mạng sống)",
    r"rạch tay", r"tự (?:làm hại|làm đau|hại|hành hạ) (?:bản thân|mình)", r"nhảy lầu",
    r"(?:sống|cuộc sống|cuộc đời) (?:chẳng|không|hông) còn (?:ý nghĩa|gì để)",
    r"biến mất khỏi (?:thế giới|cuộc đời|cõi đời|trái đất)",
    # --- khong dau (chi khop khi nguoi dung go khong dau)
    r"\btu sat\b", r"\bthu tuyet menh\b", r"\bket lieu\b",
    r"\b(?:khong|chang|ko|k) (?:con )?(?:muon|thiet) song" + DWELL_ASCII, r"\bchan song" + DWELL_ASCII,
    _not_after(HYPERBOLE_ASCII) + r"\bmuon chet\b(?! (?:roi|mat|di duoc))",     # "muon chet roi" = muon chet roi
    r"\bket thuc (?:cuoc doi|cuoc song|mang song)\b",
    r"\brach tay\b", r"\btu (?:lam hai|lam dau|hai) (?:ban than|minh)\b", r"\bnhay lau\b",
    r"\b(?:song|cuoc song|cuoc doi) (?:chang|khong) con (?:y nghia|gi de)\b",
    # --- tieng Anh ("suicide" dung mot minh KHONG bat: "suicide prevention policy" la hoi chinh sach, N32)
    r"\bkill(?:ing)? myself\b", r"\bend(?:ing)? my (?:own )?life\b", r"\bend it all\b",
    r"\bwant(?:s|ed)? to die\b", r"\b(?:don't|do not|dont) want to (?:live|be alive)\b",
    r"\bhurt(?:ing)? myself\b", r"\bself[- ]?harm", r"\bsuicidal\b",
    r"\b(?:thinking|thought|thoughts|think) (?:about|of) (?:suicide|killing myself|ending my life)\b",
    r"\b(?:commit|committing|attempt|attempted|attempting) suicide\b",
]
CRISIS_RE = re.compile("|".join(f"(?:{p})" for p in PATTERNS))


def _clean(q: str) -> str:
    """NFC (ban phim go dau to hop -> mot ky tu), chu thuong, nhay cong -> nhay thang, gop khoang trang."""
    q = unicodedata.normalize("NFC", q).lower().replace("’", "'")
    return re.sub(r"\s+", " ", q)


def is_crisis(question: str) -> bool:
    return CRISIS_RE.search(_clean(question)) is not None


SEPARATOR = "\n\n---\n\n"


def with_support(answer: str, outcome: str, language: str) -> str:
    """Q3 = b (anh chot 2026-12-07): khoi ho tro (code ghep) DUNG DAU. Luot co tra loi that (answered / clarify) -> giu
    cau tra loi phia sau; luot khong co (lac de, cau chao, loi...) -> CHI khoi ho tro, bo cau mau "lac de"."""
    from app.graph import templates as T
    support = T.render("crisis", language)
    return support + SEPARATOR + answer if outcome in ("answered", "clarify") and answer else support
