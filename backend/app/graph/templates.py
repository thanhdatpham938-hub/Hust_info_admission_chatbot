"""Cau mau song ngu Viet-Anh (PLAN - StateGraph (v1), muc 6; nguoi dung duyet 2026-10-19).

Cau mau KHONG qua LLM: tu choi, hoi lai, thong bao, loi he thong deu kiem duoc tuyet doi (AC7, AC9) va nhanh.
Danh sach lua chon dung tu `candidates` cua tool, khong do LLM viet. Ngon ngu khac Viet-Anh: in ca hai ban.
"""

OFFICIAL_URL = "https://ts.hust.edu.vn"     # trang tuyen sinh chinh thuc: mac dinh khi khong ro don vi (B10)

# B10 (PLAN - Dot 4 Trai nghiem, buoc A; anh chot 2026-12-08): cau "khong co du lieu / khong du tin cay" chi toi DUNG
# don vi theo topic cua Router. Code ghep, LLM khong viet. Ban Dao tao KHONG dua so dien thoai (trang chinh thuc chi
# ghi so tung can bo, cac nguon lech nhau).
CONTACTS = {
    "ts": {"vi": "trang tuyển sinh chính thức: " + OFFICIAL_URL,
           "en": "the official admissions site: " + OFFICIAL_URL},
    "dt": {"vi": "Ban Đào tạo: https://ctt.hust.edu.vn, email dt@hust.edu.vn",
           "en": "the Office of Academic Affairs: https://ctt.hust.edu.vn, email dt@hust.edu.vn"},
    "ctsv": {"vi": "Ban Công tác sinh viên: https://ctsv.hust.edu.vn, email ctsv@hust.edu.vn, điện thoại 024 3869 3108",
             "en": "the Office of Student Affairs: https://ctsv.hust.edu.vn, email ctsv@hust.edu.vn, "
                   "phone 024 3869 3108"},
}
# hoc_phi -> Ban Dao tao (anh chon (b) 2026-12-08: quyet dinh hoc phi dang tren ctt.hust.edu.vn). Khong theo intent:
# hoc vu va CTSV cung REGULATION_QUERY. truong_khoa -> tuyen sinh (thong bao Khoa da co node announcement).
TOPIC_CONTACT = {"hoc_vu": "dt", "hoc_phi": "dt", "ho_tro_tai_chinh": "ctsv", "doi_song": "ctsv"}


def contact_for(topic: str | None, tools: list[str]) -> dict[str, str]:
    """{"vi", "en"} cua don vi lien he; render() tu lay ban theo ngon ngu (ca khi in song ngu).
    Khong co topic (duong tat pick_choice khong goi Router): chon theo tool; con lai -> Ban Tuyen sinh."""
    if topic is None and "tuition_fees" in tools:
        return CONTACTS["dt"]
    return CONTACTS[TOPIC_CONTACT.get(topic or "", "ts")]

# Pham vi du lieu cho cau "ban lam duoc gi". GIU KHOP voi SCOPE o frontend/components/Layout/InfoPanel.tsx
# (dot 4 se cho frontend lay tu /api/health de chi con mot ban).
SCOPE_VI = ["Điểm chuẩn 2024–2026 theo từng phương thức", "Chỉ tiêu, phương thức xét tuyển 2025–2026",
            "Tổ hợp môn theo ngành năm 2026", "Học phí theo ngành và theo tín chỉ",
            "Quy đổi chứng chỉ ngoại ngữ (IELTS, TOEFL…)", "Quy chế đào tạo, sổ tay sinh viên",
            "Thông tin các Trường, Khoa"]
SCOPE_EN = ["Cut-off scores 2024–2026 by admission method", "Quotas and admission methods 2025–2026",
            "Subject combinations by program (2026)", "Tuition by program and per credit",
            "Language-certificate conversion (IELTS, TOEFL…)", "Academic regulations, student handbook",
            "Schools and faculties"]
EXAMPLES_VI = "- Điểm chuẩn ngành IT1 năm 2025?\n- Học phí ngành Khoa học máy tính?"
EXAMPLES_EN = "- What was the 2025 cut-off score for IT1?\n- What is the tuition fee for Computer Science?"

TEMPLATES: dict[str, dict[str, str]] = {
    "other_university": {
        "vi": "Mình chỉ hỗ trợ thông tin của Đại học Bách khoa Hà Nội (HUST), không có dữ liệu về trường khác. "
              "Bạn có thể hỏi về HUST, ví dụ: \"Điểm chuẩn ngành Khoa học máy tính năm 2025?\"",
        "en": "I can only help with Hanoi University of Science and Technology (HUST) and have no data on other "
              "universities. You could ask, for example: \"What was the 2025 cut-off score for Computer Science?\""},
    # PLAN - Tinh nang con thieu (v1) 3.1 lop 3: cau chao bi sot cung roi vao day -> mo dau trung tinh, khong
    # "khong ho tro duoc"; van la tu choi (AC7) vi khong tra loi noi dung ngoai pham vi.
    "off_topic": {
        "vi": "Mình là Hút con, trợ lý tra cứu tuyển sinh và học vụ của Đại học Bách khoa Hà Nội, nên chỉ trả lời "
              "các câu về điểm chuẩn, chỉ tiêu, học phí, ngành học, quy đổi chứng chỉ ngoại ngữ, quy chế đào tạo. "
              "Bạn thử hỏi mình, ví dụ:\n" + EXAMPLES_VI,
        "en": "I'm Hút con, the admissions and academic-affairs assistant of Hanoi University of Science and "
              "Technology (HUST), so I only answer questions about cut-off scores, quotas, tuition, programs, "
              "language-certificate conversion and academic regulations. You could ask, for example:\n" + EXAMPLES_EN},
    # Cau chao (3.1 lop 1): code tra loi ngay, khong goi Router. Lời do nguoi dung duyet.
    "greeting": {
        "vi": "Chào bạn! Mình là Hút con, trợ lý tra cứu tuyển sinh và học vụ của Đại học Bách khoa Hà Nội. Bạn muốn "
              "hỏi về điểm chuẩn, học phí, ngành học hay quy chế?",
        "en": "Hi! I'm Hút con, the admissions and academic-affairs assistant of Hanoi University of Science and "
              "Technology (HUST). Would you like to ask about cut-off scores, tuition, programs or regulations?"},
    "thanks": {
        "vi": "Không có gì! Bạn cần tra thêm gì cứ hỏi mình nhé.",
        "en": "You're welcome! Feel free to ask if you need anything else."},
    "goodbye": {
        "vi": "Chúc bạn một ngày tốt lành! Khi cần tra cứu thông tin HUST, bạn quay lại nhé.",
        "en": "Have a nice day! Come back whenever you need information about HUST."},
    "capabilities": {
        "vi": "Mình là Hút con, trợ lý tra cứu tuyển sinh và học vụ của Đại học Bách khoa Hà Nội. Mình trả lời "
              "được:\n" + "\n".join(f"- {s}" for s in SCOPE_VI) + "\n\nMọi con số lấy từ dữ liệu chính thức của nhà "
              "trường và có ghi nguồn. Bạn thử hỏi, ví dụ:\n" + EXAMPLES_VI,
        "en": "I'm Hút con, the admissions and academic-affairs assistant of Hanoi University of Science and "
              "Technology (HUST). I can answer about:\n" + "\n".join(f"- {s}" for s in SCOPE_EN) + "\n\nEvery "
              "number comes from the university's official data, with sources. You could ask, for example:\n"
              + EXAMPLES_EN},
    "other_language": {
        "vi": "Mình hỗ trợ tiếng Việt và tiếng Anh. Bạn vui lòng hỏi lại bằng một trong hai ngôn ngữ này.",
        "en": "I support Vietnamese and English. Please ask again in one of these languages."},
    "empty_input": {                                  # PLAN Toi uu Router A (nguoi dung duyet 2026-11-25)
        "vi": "Bạn chưa nhập câu hỏi. Bạn muốn hỏi gì về tuyển sinh hoặc học vụ của HUST?",
        "en": "You haven't entered a question. What would you like to know about HUST admissions or academics?"},
    "too_long": {
        "vi": "Câu hỏi hơi dài. Bạn vui lòng tóm tắt trong vài câu (dưới 1.000 ký tự) để mình tra cứu chính xác hơn.",
        "en": "Your question is a bit long. Please summarize it in a few sentences (under 1,000 characters) so I can "
              "look it up more accurately."},
    "missing_info": {
        "vi": "Bạn muốn hỏi về {missing_info} nào? Ví dụ: \"Điểm chuẩn ngành IT1 năm 2025?\"",
        "en": "Could you be more specific about what you'd like to know? For example: \"What was the 2025 cut-off "
              "score for IT1?\""},
    "ambiguous": {
        "vi": "\"{mention}\" có thể là một trong các {kind} sau, bạn muốn hỏi cái nào?\n{choices}\n"
              "Bạn có thể bấm chọn, gõ mã hoặc số thứ tự.",
        "en": "\"{mention}\" could be one of the following {kind}. Which one do you mean?\n{choices}\n"
              "You can click, type the code or the number."},
    "too_many_choices": {
        "vi": "Mình tra được tối đa 3 {kind} mỗi lần. Bạn chọn giúp tối đa 3 trong danh sách:\n{choices}",
        "en": "I can look up at most 3 {kind} at a time. Please pick up to 3:\n{choices}"},
    "unclear": {
        "vi": "Mình chưa rõ bạn chọn cái nào. Bạn bấm chọn, gõ mã ({codes}) hoặc số thứ tự nhé.\n{choices}",
        "en": "I'm not sure which one you mean. Please click, type the code ({codes}) or the number.\n{choices}"},
    "released": {
        "vi": "Mình bỏ câu hỏi về \"{mention}\" để không chọn nhầm. Bạn có thể hỏi lại kèm mã, ví dụ "
              "\"Điểm {example} năm 2025\", hoặc hỏi câu khác.",
        "en": "I've dropped the question about \"{mention}\" to avoid picking the wrong one. You can ask again with "
              "a code, e.g. \"{example} cut-off score 2025\", or ask something else."},
    "cancel": {                                       # nguoi dung sua 2026-10-19: bo "Da bo cau hoi truoc"
        "vi": "Bạn còn cần giải đáp thắc mắc nào nữa không?",
        "en": "Is there anything else you'd like to ask?"},
    "too_many": {
        "vi": "Vui lòng hỏi từng ngành/năm để đảm bảo độ chính xác (tối đa 3 ngành, 3 năm, 3 phương thức mỗi câu).",
        "en": "Please ask about fewer programs/years at a time (at most 3 programs, 3 years and 3 methods per "
              "question)."},
    "not_found": {
        "vi": "Mình chưa có dữ liệu về {missing}.{available} Bạn có thể kiểm tra tại {contact}",
        "en": "I don't have data on {missing}.{available} You can check {contact}"},
    # B04/B05 (PLAN - Sua loi P0 (v1), buoc B): danh sach do tool sinh tu bang du lieu (Missing.options)
    "method_not_recognized": {
        "vi": "Mình chưa nhận ra phương thức \"{mention}\". Với năm bạn hỏi, dữ liệu có điểm chuẩn theo các phương "
              "thức:\n{options}\nBạn hỏi lại theo một phương thức trong danh sách nhé.",
        "en": "I couldn't recognize the admission method \"{mention}\". For the year you asked, cut-off scores are "
              "available for these methods (Vietnamese names):\n{options}\nPlease ask again with one of them."},
    "group_not_recognized": {
        "vi": "Mình chưa nhận ra nhóm chương trình \"{mention}\". Các nhóm hiện có: {options}.",
        "en": "I couldn't recognize the program group \"{mention}\". Available groups (Vietnamese names): {options}."},
    "low_confidence": {
        "vi": "Mình không tìm thấy thông tin đủ tin cậy trong nguồn dữ liệu hiện tại để trả lời câu này. Bạn có thể "
              "kiểm tra tại {contact}",
        "en": "I couldn't find reliable enough information in my current sources to answer this. Please check "
              "{contact}"},
    "announcement": {
        "vi": "Thông báo và tin tức của {faculty} thay đổi thường xuyên nên mình chưa tra trực tiếp được. Bạn xem "
              "tại kênh chính thức: {url}",
        "en": "{faculty}'s announcements change frequently, so I can't look them up directly yet. Please see the "
              "official channel: {url}"},
    "database_error": {
        "vi": "Xin lỗi, hệ thống đang gặp sự cố khi tra dữ liệu. Bạn vui lòng thử lại sau ít phút.",
        "en": "Sorry, the system ran into a problem while looking up data. Please try again in a few minutes."},
    "llm_error": {
        "vi": "Xin lỗi, mình đang không xử lý được câu hỏi lúc này. Bạn vui lòng thử lại sau ít phút.",
        "en": "Sorry, I can't process your question right now. Please try again in a few minutes."},
    "no_tool": {
        "vi": "Mình chưa xác định được bạn cần tra thông tin gì. Bạn thử hỏi cụ thể hơn, ví dụ kèm tên ngành hoặc "
              "năm.",
        "en": "I couldn't tell what information you need. Please try a more specific question, e.g. with a program "
              "name or year."},
}
TEMPLATES["internal_error"] = TEMPLATES["database_error"]   # nguoi dung chi can biet "su co, thu lai"
# Cau khung hoang (PLAN Dot 3 buoc C; anh duyet loi + so lien he 2026-12-07). Code ghep, LLM KHONG viet. Khong dua
# tong dai 111 (danh cho tre em). Gio truc Ngay Mai cac nguon lech nhau -> chi tro toi trang cua ho.
# So 024 6290 6566 lay tu fanpage Phong Tu van Tam ly DHBK (anh chon); doi so thi sua O DAY va test_crisis.HOTLINES.
TEMPLATES["crisis"] = {
    "vi": "Mình rất tiếc khi bạn đang phải trải qua cảm giác này. Bạn không cần một mình chịu đựng, hãy nói chuyện "
          "với một người có thể giúp bạn ngay:\n"
          "- **Nếu bạn đang gặp nguy hiểm: gọi ngay 115.**\n"
          "- Đường dây nóng Ngày Mai (hỗ trợ tâm lý, miễn phí): **096 306 1414**. Giờ trực xem ở "
          "duongdaynongngaymai.vn.\n"
          "- Phòng Tư vấn Tâm lý ĐHBK Hà Nội: phòng 101-C1, **024 6290 6566**, email ssu@hust.edu.vn "
          "(miễn phí, giữ bí mật cho sinh viên).\n\n"
          "Bạn cũng có thể nhắn cho một người thân hoặc bạn bè mà bạn tin tưởng ngay lúc này.",
    "en": "I'm really sorry you're going through this. You don't have to face it alone. Please reach out to someone "
          "who can help right now:\n"
          "- **If you are in immediate danger, call 115.**\n"
          "- Ngay Mai hotline (free emotional support, Vietnamese): **096 306 1414**. Hours at "
          "duongdaynongngaymai.vn.\n"
          "- HUST Student Counseling Office: room 101-C1, **024 6290 6566**, email ssu@hust.edu.vn.\n\n"
          "You can also reach out to a friend or family member you trust right now."}
# Qua tran chi phi ngay (PLAN Dot 3 buoc B): API tra kem loi 503, chua biet ngon ngu -> render "other"
TEMPLATES["daily_limit"] = {
    "vi": "Xin lỗi, hôm nay hệ thống đã hết lượt trả lời. Bạn quay lại sau 0 giờ nhé. "
          f"Thông tin chính thức xem tại {OFFICIAL_URL}.",
    "en": "Sorry, the assistant has reached today's limit. Please come back after midnight (Vietnam time). "
          f"Official information: {OFFICIAL_URL}."}

KIND = {"program": ("ngành", "programs"), "program_group": ("ngành", "programs"),
        "faculty": ("Trường/Khoa", "schools/faculties"), "cohort": ("khoá", "cohorts"),
        "purpose": ("mục đích", "purposes"), "certificate": ("chứng chỉ", "certificates"),
        "method": ("phương thức", "methods")}


def _one(code: str, lang: str, **kw) -> str:
    """Tham so dang {"vi", "en"} (vd `contact`) -> lay ban dung ngon ngu cua cau."""
    kw = {k: v[lang] if isinstance(v, dict) else v for k, v in kw.items()}
    return TEMPLATES[code][lang].format(**kw)


def render(code: str, language: str, **kw) -> str:
    """language: vi | en | other. Ngon ngu khac -> in ca hai ban (khong biet nguoi hoi doc duoc gi)."""
    if language == "en":
        return _one(code, "en", **kw)
    if language == "other":
        return _one(code, "vi", **kw) + "\n\n" + _one(code, "en", **kw)
    return _one(code, "vi", **kw)


def kind_name(entity_type: str, language: str) -> str:
    vi, en = KIND.get(entity_type, KIND["program"])
    return en if language == "en" else vi


def choices_block(candidates: list[dict]) -> str:
    return "\n".join(f"{i}. {c['code']} – {c['name']}" for i, c in enumerate(candidates, 1))


def clarify_prompt(code: str, language: str, **kw) -> str:
    """Cau hoi lai KHONG kem danh sach lua chon, cho frontend ve the tu `choices` (PLAN - Frontend 5.4, phuong an C).
    Dung chinh mau cau cua `answer` voi danh sach rong, bo dong trong: hai ban luon cung loi, khong them mau moi."""
    text = render(code, language, **{**kw, "choices": ""})
    return "\n".join(line for line in text.splitlines() if line.strip())


def missing_parts(results: list[dict], language: str) -> tuple[str, str]:
    """Tu ToolResult.missing -> ("chỉ tiêu năm 2024", " Hiện có dữ liệu năm 2025, 2026.") (PRD 13.2)."""
    whats, years = [], set()
    for r in results:
        for m in r.get("missing") or []:
            if m.get("what") and m["what"] not in whats:
                whats.append(m["what"])
            years.update(m.get("available_years") or [])
    what = ", ".join(whats) if whats else ("nội dung bạn hỏi" if language != "en" else "what you asked")
    if not years:
        return what, ""
    ys = ", ".join(str(y) for y in sorted(years))
    return what, (f" Hiện có dữ liệu năm {ys}." if language != "en" else f" Data is available for {ys}.")
