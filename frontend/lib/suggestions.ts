// Câu gợi ý (PLAN - Frontend Q5): chỉ câu dữ liệu dự án trả lời được, không gợi ý thứ không có (lịch thi TSA…).
export type SuggestionIcon = "score" | "fee" | "cert" | "rule";

export interface Suggestion {
  label: string;
  question: string;
  icon: SuggestionIcon;
}

export const SUGGESTIONS: Suggestion[] = [
  { label: "Điểm chuẩn", question: "Điểm chuẩn ngành Khoa học Máy tính 2025?", icon: "score" },
  { label: "Học phí", question: "Học phí ngành IT1 năm 2026?", icon: "fee" },
  { label: "Quy đổi IELTS", question: "IELTS 6.5 quy đổi được bao nhiêu điểm?", icon: "cert" },
  { label: "Cảnh báo học tập", question: "Khi nào sinh viên bị cảnh báo học tập?", icon: "rule" },
];
