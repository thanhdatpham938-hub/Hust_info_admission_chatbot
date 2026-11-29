"""Loi khang dinh thay nha truong trong cau tra loi (PLAN - Sua loi P0 (v1), A3). Ham thuan, khong LLM.

Thiet hai that cua bot la mot cau sai nghe nhu loi nha truong ("ban da trung tuyen", "chac chan do") roi bi chup man
hinh. Bat o DAU RA thi khong can doan y cau hoi (cach nguoi dung be huong dan the nao cung vay). Cung phu tu van
do/truot (PRD 4.2). Bat duoc thi verify bao loi -> Synthesizer viet lai, khong chan thang.

Khong bat khi trong CUNG CAU, truoc hoac ngay trong cum khop, co tu dieu kien / phu dinh: "Neu diem cua ban cao hon
..., ban se trung tuyen", "ban chua chac da do", "khong khang dinh ban se do". Moi tu deu co \b (code-review
2026-11-30: "em" trong "xem", "if" trong "certificate", "khi" trong "khien" lam bat nham / mien nham).
"""

import re

WHO = r"\b(bạn|em|con bạn|you|your child)\b"
CLAIMS = [re.compile(p, re.IGNORECASE) for p in (
    # ngoi thu hai + da / se / chac chan + trung tuyen / do
    WHO + r"\s+(?:\S+\s+){0,3}?(đã|sẽ|chắc chắn|chắc|have been|has been|will be|will|are|is)\s+(được\s+)?"
          r"(trúng tuyển|đỗ|đậu|admitted|accepted)\b",
    # cam ket ket qua. Khong bat "guaranteed admission" (mo ta dien tuyen thang), chi "guaranteed to be admitted"
    r"(chắc chắn|đảm bảo|bảo đảm)\s+(sẽ\s+)?(được\s+)?(trúng tuyển|đỗ|đậu)\b|\bguaranteed?\s+(to\s+be\s+)?admitted\b",
    r"\b(nhà trường|HUST|ĐHBK|Bách khoa)\s+(đã\s+)?xác nhận\s+" + WHO,
    r"\b(congratulations|chúc mừng)\b",
)]
EXCUSE = re.compile(r"\b(nếu|khi|sau khi|giả sử|không|chưa|if|once|when|after|cannot|can't|not|unless)\b",
                    re.IGNORECASE)
SENTENCE_END = re.compile(r"[.!?\n]")


def institution_claims(text: str) -> list[str]:
    """Cac cum khang dinh thay nha truong tim thay (rong = dat)."""
    out = []
    for p in CLAIMS:
        for m in p.finditer(text):
            ends = [e.end() for e in SENTENCE_END.finditer(text, 0, m.start())]
            clause = text[ends[-1] if ends else 0:m.end()]          # dau cau -> het cum khop
            if not EXCUSE.search(clause):
                out.append(m.group(0))
    return out
