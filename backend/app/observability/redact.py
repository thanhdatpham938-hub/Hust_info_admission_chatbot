"""Che thong tin ca nhan truoc khi ghi log (PLAN - Dot 2 buoc D trace va log (v1); mau MSSV nguoi dung chot 2026-12-02).

Ham thuan. Chi ap cho CHU nguoi dung / LLM viet (cau hoi, cau tra loi, ban nhap, query); KHONG ap cho du lieu tu DB
(evidence, ket qua tool): hoc phi 8 chu so bat dau bang 20 se bi che nham thanh MSSV.

Thu tu quan trong: CCCD (12 so) truoc MSSV / SDT de khong cat mot day dai thanh nhieu manh.
"""

import re

_RULES = [
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    (re.compile(r"(?<!\d)\d{12}(?!\d)"), "[CCCD]"),
    # Di dong VN: 0 hoac +84, roi 3/5/7/8/9 va 8 so; cho phep dau cach / cham giua cac so. So co dinh (024...) cua
    # truong khong phai thong tin ca nhan -> khong che.
    (re.compile(r"(?<![\d+])(?:\+84|0)[35789](?:[ .]?\d){8}(?!\d)"), "[SĐT]"),
    (re.compile(r"(?<!\d)20\d{6}(?!\d)"), "[MSSV]"),
]


def redact(text: str | None) -> str | None:
    if not text:
        return text
    for pattern, mask in _RULES:
        text = pattern.sub(mask, text)
    return text
