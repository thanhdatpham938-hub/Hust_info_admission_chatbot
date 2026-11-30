"""Cau chao / cam on / tam biet / "ban lam duoc gi" (PLAN - Tinh nang con thieu (v1), 3.1 lop 1).

Code tra loi ngay, khong goi Router. Chi khop CA TIN NHAN sau khi chuan hoa: "chao ban, diem IT1 2025?" van di Router
(bai hoc B01: khop mot phan cau thi chan nham cau hoi that). Cau chao bi sot van di Router -> GENERAL_OFF_TOPIC ->
cau `off_topic` than thien (lop 3), nen danh sach chi can phu cach viet pho bien, khong can day du.
Tu qua ngan / de trung nghia ("lo", "bai" = bài, "ty" = tỷ, "b" = chon phuong an B) KHONG dua vao danh sach.
"""

import re

from app.entity_resolution.normalize import normalize
from app.graph.router import VI_LETTERS

# Tu dem va loi goi o dau / cuoi cau, bo lap lai: "e chao ad a" -> "chao", "ok cam on ban nhieu nhe" -> "cam on".
# Tach dau / cuoi: "lam" (lắm) chi bo o cuoi, khong thi "lam duoc gi" mat chu. Luon giu lai it nhat mot tu:
# tin nhan CHI co tu dem ("ok", "ban oi") -> khong phai cau chao, de Router quyet.
CALLS = {"bot", "ban", "cau", "ad", "admin", "em", "e", "anh", "chi", "minh", "hut con", "hutcon"}
LEAD = CALLS | {"da", "vang", "u", "ok", "oke", "oki", "okay", "okie", "uh", "um", "toi"}
TRAIL = CALLS | {"a", "ah", "nhe", "nha", "nhen", "ne", "oi", "ok", "moi nguoi", "ca nha", "nhieu", "lam",
                 "rat nhieu", "luon", "bro", "so much", "very much"}
SMALLTALK = {
    "greeting": {"chao", "xin chao", "chao buoi sang", "chao buoi chieu", "chao buoi toi", "alo", "a lo", "allo",
                 "he lo", "helu", "hihi", "hehe",
                 "hi", "hello", "helo", "hey", "yo", "hey there", "hello there", "hi there", "good morning",
                 "good afternoon", "good evening"},
    "thanks": {"cam on", "cam ta", "camon", "c on", "cam on nhe", "da cam on", "cam on da giup", "cam on vi da giup",
               "cam on da giup do",
               "thanks", "thank", "tks", "thks", "thx", "ths", "thank you", "thank u", "thanks u", "thanks a lot",
               "many thanks", "thank you for your help"},
    "goodbye": {"tam biet", "chao tam biet", "hen gap lai", "bai bai", "pp", "bb",
                "bye", "bye bye", "bye nhe", "goodbye", "good bye", "see you"},
    "capabilities": {"lam duoc gi", "co the lam gi", "lam gi", "giup duoc gi", "giup gi", "co the giup gi",
                     "ho tro gi", "ho tro duoc gi", "co the ho tro gi", "la ai", "biet gi", "biet nhung gi",
                     "tra loi duoc gi", "hoi duoc gi", "co the hoi gi", "hoi gi",
                     "help", "what can you do", "who are you", "what do you do", "how can you help", "what can i ask"},
}
# Ngon ngu tra loi (nguoi dung chot 2026-12-01, sua sau review):
#   - co dau tieng Viet, hoac cum thuan Viet ("cam on", "chao") -> tieng Viet, ke ca khi luot truoc tieng Anh
#   - cum tieng Anh >= 2 tu ("thank you", "good morning") -> tieng Anh
#   - TU DON tieng Anh nguoi Viet go nhieu ("hi", "thanks", "bye", "help") -> theo luot truoc
EN_WORDS = {"thank", "thanks", "you", "u", "so", "much", "very", "a", "lot", "many", "for", "your", "help", "what",
            "can", "do", "who", "are", "how", "i", "ask", "good", "morning", "afternoon", "evening", "there", "see",
            "hello", "hi", "hey", "yo", "bye", "goodbye", "tks", "thks", "thx", "ths", "helo"}


def _squash(text: str) -> str:
    """Gop chu keo dai trong TUNG TU dai hon 2 ky tu: "hellooo" -> "helo", "camonnn" -> "camon". Tu 1-2 ky tu
    giu nguyen ("bb", "pp" khong thanh "b", "p" = chon phuong an). Ap ca hai phia nen "hello" van khop."""
    return " ".join(re.sub(r"(.)\1+", r"\1", w) if len(w) > 2 else w for w in text.split())


def _phrases(words: set[str]) -> list[list[str]]:
    return sorted((_squash(w).split() for w in words), key=len, reverse=True)       # cum dai truoc


_LEAD, _TRAIL = _phrases(LEAD), _phrases(TRAIL)
_KIND = {_squash(p): kind for kind, phrases in SMALLTALK.items() for p in phrases}
_EN_WORDS = {_squash(w) for w in EN_WORDS}


def _strip_fillers(words: list[str]) -> list[str]:
    changed = True
    while changed:
        changed = False
        for f in _LEAD:
            if len(words) > len(f) and words[:len(f)] == f:
                words, changed = words[len(f):], True
        for f in _TRAIL:
            if len(words) > len(f) and words[-len(f):] == f:
                words, changed = words[:-len(f)], True
    return words


def _core(question: str) -> tuple[list[str], list[str]]:
    raw = _squash(normalize(question)).split()
    return raw, _strip_fillers(list(raw))


def smalltalk_kind(question: str) -> str | None:
    """greeting | thanks | goodbye | capabilities, hoac None (khong phai cau chao -> Router)."""
    _, core = _core(question)
    return _KIND.get(" ".join(core))


def smalltalk_language(question: str, last_language: str) -> str:
    """vi | en cho cau tra loi mot cau chao (xem quy tac o EN_WORDS)."""
    if VI_LETTERS.search(question):
        return "vi"
    raw, core = _core(question)
    if len(raw) >= 2 and all(w in _EN_WORDS for w in raw):
        return "en"
    if len(core) == 1 and core[0] in _EN_WORDS:
        return last_language or "vi"
    return "vi"
