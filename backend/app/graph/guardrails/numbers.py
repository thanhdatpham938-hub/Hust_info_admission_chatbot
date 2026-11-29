"""Kiem so trong cau tra loi (PLAN - Synthesizer (v1), muc 4.1; AC5).

Moi so trong cau tra loi phai co trong du lieu tool (hoac la nam / diem nguoi dung tu neu khi xin tu van).
Dau phay / dau cham mo ho giua hai ngon ngu ("82,10" vi = "82.10" en; "26.000.000" vi = "26,000,000" en) nen moi so
thu CA HAI cach doc, mot cach khop la dat. "26 triệu" / "26 million" nhan them 10^6.

B02 (PLAN - Sua loi P0 (v1), A2, 2026-11-30): moi cach doc mang NHAN.
  int    so tran "24", "2025"                      -> khop moi so trong du lieu
  dec    co phan thap phan "2,0", "29,39", "6.5"   -> CHI khop so viet thap phan trong van ban, hoac so float cua bang
  group  phan cach nghin "33.000.000", "26 triệu"   -> khop moi so
Vi sao: so thu tu khoan ("2. Han che...") la so tran; nguong CPA luon viet thap phan. Truoc day "2,0" bia ra khop
"2." nen lot (S12). Chi bo qua so DEM nho viet tran (0-10, "3 phuong thuc"); "2,0", "9.0" van kiem.
"""

import re
from collections.abc import Iterable

NUM = re.compile(r"(?<![\w.,])(\d+(?:[.,]\d+)*)(?![\w])")
SCALE = re.compile(r"^\s*(triệu|tr\b|million|tỷ|billion|nghìn|ngàn|thousand)", re.I)
SCALES = {"triệu": 1e6, "tr": 1e6, "million": 1e6, "tỷ": 1e9, "billion": 1e9, "nghìn": 1e3, "ngàn": 1e3,
          "thousand": 1e3}
CITATION = re.compile(r"\[\d+\]")
LIST_MARKER = re.compile(r"^\s*\d+[.)]\s", re.M)
URL = re.compile(r"https?://\S+")
SMALL_INT_MAX = 10       # so dem trong cau ("3 phuong thuc", "2 bang") khong bat buoc co trong du lieu

Reading = tuple[float, str]          # (gia tri, "int" | "dec" | "group")


def _labeled(token: str) -> set[Reading]:
    seps = [c for c in token if c in ".,"]
    if not seps:
        return {(float(token), "int")}
    out: set[Reading] = set()
    parts = re.split(r"[.,]", token)
    if len(seps) == 1:
        a, b = parts
        out.add((float(f"{a}.{b}"), "dec"))                 # dau la thap phan
        if len(b) == 3:
            out.add((float(a + b), "group"))                # dau la phan cach nghin
        return out
    last = token[max(token.rfind("."), token.rfind(","))]
    if all(len(p) == 3 for p in parts[1:]):
        out.add((float("".join(parts)), "group"))           # 26.000.000 / 26,000,000
    if len(set(seps)) == 2 and seps[-1] == last:            # 1.234,5 hoac 1,234.5
        out.add((float("".join(parts[:-1]) + "." + parts[-1]), "dec"))
    return out or {(float("".join(parts)), "group")}


def readings(token: str) -> set[float]:
    """Moi cach doc hop ly cua mot chuoi so."""
    return {v for v, _ in _labeled(token)}


def _extract_labeled(text: str) -> list[tuple[str, set[Reading]]]:
    text = URL.sub(" ", CITATION.sub(" ", LIST_MARKER.sub(" ", text)))
    out = []
    for m in NUM.finditer(text):
        vals = _labeled(m.group(1))
        sc = SCALE.match(text[m.end():])
        if sc:
            k = SCALES[sc.group(1).lower()]
            vals = vals | {(v * k, "group") for v, _ in vals}
        out.append((m.group(1), vals))
    return out


def extract(text: str) -> list[tuple[str, set[float]]]:
    """[(chuoi goc, cac gia tri co the)] — bo [n], dau dong danh sach, URL."""
    return [(raw, {v for v, _ in vals}) for raw, vals in _extract_labeled(text)]


def _walk(obj, on_number, on_text) -> None:
    def walk(x):
        if isinstance(x, bool) or x is None:
            return
        if isinstance(x, int | float):
            on_number(x)
        elif isinstance(x, str):
            on_text(x)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list | tuple):
            for v in x:
                walk(v)
    walk(obj)


def numbers_in(obj) -> set[float]:
    """Moi so o BAT KY DAU trong du lieu (so, va so nam trong chuoi: "4 - 5,5 năm", so trang, so Dieu)."""
    found: set[float] = set()

    def num(x):
        found.add(float(x))
        found.add(abs(float(x)))         # chenh lech -0,36: "IT1 cao hon 0,36" la dung (PLAN Sua loi, buoc 1)

    def text(s):
        for _, vals in extract(s):
            found.update(vals)
    _walk(obj, num, text)
    return found


def decimals_in(obj) -> set[float]:
    """So duoc phep VIET DANG THAP PHAN: moi so cua du lieu BANG (int lan float: diem 19.0, diem thuong 1 -> "1,0")
    va so co phan thap phan trong chuoi ("2,0-2,49", "CPA ≥ 2,5"). So tran trong CHUOI ("2. Han che" cua van ban)
    khong tinh: day la goc lot S12 (B02). code-review 2026-11-30: truoc day bo ca int cua bang -> bao nham "1,0"."""
    found: set[float] = set()

    def num(x):
        found.update({float(x), abs(float(x))})

    def text(s):
        for _, vals in _extract_labeled(s):
            found.update(v for v, kind in vals if kind == "dec")
    _walk(obj, num, text)
    return found


def _close(a: float, pool: Iterable[float]) -> bool:
    return any(abs(a - b) <= max(1e-6, 1e-9 * abs(b)) or round(a, 2) == round(b, 2) for b in pool)


def question_numbers(question: str, advice: bool) -> set[float]:
    """So duoc lay tu cau hoi (va lo hong R159): chi NAM; them diem nguoi dung tu neu khi xin tu van."""
    vals = set()
    for _, vs in extract(question):
        for v in vs:
            if v.is_integer() and 1990 <= v <= 2100:
                vals.add(v)
            elif advice:
                vals.add(v)
    return vals


def strange_numbers(answer: str, allowed: set[float], decimals: set[float]) -> list[str]:
    """So trong cau tra loi khong co trong du lieu. `allowed`: moi so; `decimals`: so viet thap phan (decimals_in).
    Bo qua so dem nho viet tran."""
    bad = []
    for raw, vals in _extract_labeled(answer):
        if all(kind == "int" for _, kind in vals) and any(0 <= v <= SMALL_INT_MAX for v, _ in vals):
            continue
        if not any(_close(v, decimals if kind == "dec" else allowed) for v, kind in vals):
            bad.append(raw)
    return bad
