// Khớp backend/app/api/schemas.py và PLAN - API (v1) mục 4. Đổi schema backend thì sửa ở đây.

export interface Citation {
  n: number | null; // null: kênh của node announcement (không đánh số)
  title: string;
  url: string;
  location: string | null;
}

export interface Choice {
  code: string;
  name: string;
}

export interface Clarification {
  mention: string;
  choices: Choice[];
  // Câu hỏi lại không kèm danh sách (backend ghép, PLAN 5.4 phương án C). Thiếu ở tin cũ trong lịch sử → hiện answer
  prompt?: string;
}

export interface Metadata {
  intent: string | null;
  language: string | null;
  error_code: string | null;
  fallback_reason: string | null;
  used_template: boolean;
  rewrites: number;
}

export interface ChatResponse {
  thread_id: string;
  answer: string;
  citations: Citation[];
  clarification: Clarification | null;
  suggestions?: string[]; // câu gợi ý theo ngữ cảnh (PLAN Đợt 4 bước B); backend cũ không gửi
  metadata: Metadata;
  turn_id?: string | null; // mã lượt cho 👍👎 (bước C); null khi máy chủ tắt log → ẩn nút
}

/** Lý do khi bấm 👎 (khớp FeedbackReason ở backend/app/api/schemas.py). */
export type FeedbackReason = "sai_thong_tin" | "khong_dung_y" | "thieu_thong_tin" | "khac";

export interface Feedback {
  rating: "up" | "down";
  reason?: FeedbackReason;
  comment?: string;
}

export interface FeedbackRequest extends Feedback {
  thread_id: string;
  turn_id: string;
}

export interface ChatRequest {
  thread_id: string;
  message: string;
  choice?: string | null;
}

export type Step = "routing" | "searching" | "writing" | "checking";

/** Mã lỗi ngoài graph (ErrorBody.error_code) + NETWORK_ERROR do frontend tự đặt khi không gọi được máy chủ. */
/** DAILY_LIMIT: hết trần chi phí ngày của cả hệ thống (503, có `answer`); không có nút Thử lại. */
export type ErrorCode =
  | "INVALID_REQUEST" | "THREAD_BUSY" | "RATE_LIMITED" | "DAILY_LIMIT" | "INTERNAL_ERROR" | "NETWORK_ERROR";

export interface ErrorData {
  error_code: ErrorCode;
  message: string;
  answer?: string | null;
  retry_after?: number; // giây, chỉ có với RATE_LIMITED (header Retry-After)
}

/** Sự kiện SSE của /api/chat/stream (PLAN - API 4.2). */
export type StreamEvent =
  | { event: "meta"; data: { thread_id: string } }
  | { event: "status"; data: { step: Step } }
  | { event: "token"; data: { text: string } }
  | { event: "replace"; data: { reason: string } }
  | { event: "final"; data: ChatResponse }
  | { event: "error"; data: ErrorData }
  | { event: "done"; data: Record<string, never> };
