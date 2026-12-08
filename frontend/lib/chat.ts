// Luật đổi state của một cuộc trò chuyện (PLAN - Frontend 3.2, seam S2). Hàm thuần: không gọi mạng, không sinh mã.
import type { Citation, Clarification, ErrorData, Feedback, Metadata, Step, StreamEvent } from "./types";

export interface UserMessage {
  id: string;
  role: "user";
  text: string;
  choice?: string | null; // mã lựa chọn khi gửi bằng thẻ: "Thử lại" phải gửi lại cả mã
}

export interface BotMessage {
  id: string;
  role: "bot";
  text: string;
  pending: boolean;
  step: Step | null;
  citations: Citation[];
  clarification: Clarification | null;
  metadata: Metadata | null;
  error: ErrorData | null;
  stopped: boolean; // người dùng bấm Dừng trước khi có final
  suggestions?: string[]; // câu gợi ý theo ngữ cảnh; tin cũ trong lịch sử không có
  turnId?: string | null; // mã lượt cho 👍👎; không có (log tắt, tin cũ) → không hiện nút
  feedback?: Feedback; // góp ý đã gửi được; lưu cùng lịch sử nên mở lại vẫn thấy đã chọn
}

export type Message = UserMessage | BotMessage;

export interface ChatState {
  threadId: string;
  messages: Message[];
  busy: boolean;
}

export type ChatAction =
  | { type: "send"; userId: string; botId: string; text: string; choice?: string | null }
  | { type: "stream"; event: StreamEvent }
  | { type: "abort" }
  | { type: "load"; threadId: string; messages: Message[] }
  | { type: "feedback"; botId: string; feedback: Feedback };

export const emptyChat = (threadId: string): ChatState => ({ threadId, messages: [], busy: false });

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case "send": {
      const user: UserMessage = { id: action.userId, role: "user", text: action.text };
      if (action.choice) user.choice = action.choice;
      const bot: BotMessage = {
        id: action.botId, role: "bot", text: "", pending: true, step: null,
        citations: [], clarification: null, metadata: null, error: null, stopped: false,
      };
      return { ...state, messages: [...state.messages, user, bot], busy: true };
    }
    case "stream":
      return onEvent(state, action.event);
    case "abort": {
      const s = patchBot(state, (m) => (m.pending ? { pending: false, step: null, stopped: true } : {}));
      return { ...s, busy: false };
    }
    case "load":
      return { threadId: action.threadId, messages: action.messages, busy: false };
    case "feedback": // theo id: tin cũ (không phải tin cuối) vẫn góp ý được
      return {
        ...state,
        messages: state.messages.map((m) => (m.role === "bot" && m.id === action.botId ? { ...m, feedback: action.feedback } : m)),
      };
  }
}

/** Mã tin bot có thẻ lựa chọn còn bấm được (PLAN 5.4): chỉ tin cuối, khi không chờ. Pending ở backend chỉ đúng cho
 *  lượt ngay sau câu hỏi lại, nên thẻ của tin cũ phải khoá. */
export function activeChoicesId(state: ChatState): string | null {
  const last = state.messages.at(-1);
  if (state.busy || !last || last.role !== "bot" || !last.clarification?.choices.length) return null;
  return last.id;
}

/** Sửa bong bóng bot cuối (bong bóng đang chờ của lượt hiện tại). */
function patchBot(state: ChatState, patch: (m: BotMessage) => Partial<BotMessage>): ChatState {
  const last = state.messages.at(-1);
  if (!last || last.role !== "bot") return state;
  return { ...state, messages: [...state.messages.slice(0, -1), { ...last, ...patch(last) }] };
}

function onEvent(state: ChatState, e: StreamEvent): ChatState {
  switch (e.event) {
    case "meta":
      return state;
    case "status":
      return patchBot(state, () => ({ step: e.data.step }));
    case "token":
      return patchBot(state, (m) => ({ text: m.text + e.data.text }));
    case "replace": // bản đang stream bị verify loại: xoá chữ đã hiện, chờ bản mới
      return patchBot(state, () => ({ text: "" }));
    case "final": // final.answer là câu chốt (có bảng, khối Nguồn): thay hẳn, không cộng dồn token
      return patchBot(state, () => ({
        text: e.data.answer, pending: false, step: null,
        citations: e.data.citations, clarification: e.data.clarification, metadata: e.data.metadata,
        suggestions: e.data.suggestions ?? [], turnId: e.data.turn_id ?? null,
      }));
    case "error": // lỗi ngoài graph: backend gửi câu xin lỗi trong answer; lỗi HTTP chỉ có message
      return patchBot(state, () => ({
        text: e.data.answer || e.data.message, pending: false, step: null, error: e.data,
      }));
    case "done":
      return { ...state, busy: false };
  }
}
