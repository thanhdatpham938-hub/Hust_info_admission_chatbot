// Lịch sử hội thoại làm giả ở trình duyệt (PLAN - Frontend 5.5, seam S4). Mỗi hội thoại = một thread_id của backend.
// Sau này có endpoint lịch sử thì chỉ thay file này, giữ nguyên giao diện hàm.
import type { Message } from "./chat";

export interface Conversation {
  id: string; // thread_id gửi lên backend
  title: string;
  createdAt: number;
  updatedAt: number;
  messages: Message[];
}

const KEY = "hust-chat:v1";
const TITLE_MAX = 40;

/** Câu hỏi đầu, cắt ở ranh giới từ cho không quá TITLE_MAX ký tự. */
function titleOf(messages: Message[]): string {
  const q = (messages.find((m) => m.role === "user")?.text ?? "Cuộc trò chuyện mới").trim().replace(/\s+/g, " ");
  if (q.length <= TITLE_MAX) return q;
  const cut = q.slice(0, TITLE_MAX + 1);
  const space = cut.lastIndexOf(" ");
  return (space > 0 ? cut.slice(0, space) : q.slice(0, TITLE_MAX)).trimEnd() + "…";
}

const MAX_CONVERSATIONS = 50;
const DAY = 24 * 60 * 60 * 1000;

export interface HistoryGroup {
  label: string;
  items: Conversation[];
}

/** Nhóm cho cột lịch sử, theo ngày lịch ở giờ máy người dùng. `convs` đã xếp mới nhất trước. */
export function groupByDate(convs: Conversation[], now: number): HistoryGroup[] {
  const d = new Date(now);
  const today = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const groups: HistoryGroup[] = [
    { label: "Hôm nay", items: convs.filter((c) => c.updatedAt >= today) },
    { label: "7 ngày qua", items: convs.filter((c) => c.updatedAt < today && c.updatedAt >= today - 7 * DAY) },
    { label: "Cũ hơn", items: convs.filter((c) => c.updatedAt < today - 7 * DAY) },
  ];
  return groups.filter((g) => g.items.length);
}

/** Bỏ lượt chưa xong (bot đang chờ) và lượt người dùng bấm Dừng, cùng câu hỏi của lượt đó: backend huỷ lượt khi
 *  kết nối đóng, không ghi vào ngữ cảnh. Giữ lại thì lịch sử lệch với điều backend nhớ. */
function settled(messages: Message[]): Message[] {
  const out: Message[] = [];
  for (const m of messages) {
    if (m.role === "bot" && (m.pending || m.stopped)) {
      if (out.at(-1)?.role === "user") out.pop();
      continue;
    }
    out.push(m);
  }
  return out;
}

/** Chuỗi so sánh tin nhắn bỏ phần góp ý 👍👎. */
function withoutFeedback(messages: Message[]): string {
  return JSON.stringify(messages.map((m) => (m.role === "bot" ? { ...m, feedback: undefined } : m)));
}

export function createHistory(storage: Storage, now: () => number = Date.now) {
  // localStorage có thể bị tắt (ẩn danh), đầy, hoặc chứa dữ liệu hỏng: chat vẫn chạy, chỉ không lưu lịch sử
  const read = (): Conversation[] => {
    try {
      const v = JSON.parse(storage.getItem(KEY) ?? "[]");
      return Array.isArray(v) ? v : [];
    } catch {
      return [];
    }
  };
  const write = (all: Conversation[]) => {
    try {
      storage.setItem(KEY, JSON.stringify(all));
    } catch {
      // bỏ qua
    }
  };

  return {
    list(): Conversation[] {
      return read().sort((a, b) => b.updatedAt - a.updatedAt);
    },

    save(id: string, messages: Message[]): void {
      const kept = settled(messages);
      if (!kept.some((m) => m.role === "bot")) return;
      const all = read();
      const old = all.find((c) => c.id === id);
      // Không có gì mới (chỉ mở xem hội thoại cũ): giữ nguyên thời gian, không đẩy lên đầu danh sách
      if (old && JSON.stringify(old.messages) === JSON.stringify(kept)) return;
      // Chỉ thêm 👍👎 vào tin cũ (review đợt 4): lưu góp ý nhưng giữ thời gian, không đẩy hội thoại lên "Hôm nay"
      const t = old && withoutFeedback(old.messages) === withoutFeedback(kept) ? old.updatedAt : now();
      const conv: Conversation = { id, title: old?.title ?? titleOf(kept), createdAt: old?.createdAt ?? t, updatedAt: t, messages: kept };
      const rest = all.filter((c) => c.id !== id).sort((a, b) => b.updatedAt - a.updatedAt);
      write([conv, ...rest].slice(0, MAX_CONVERSATIONS));
    },

    remove(id: string): void {
      write(read().filter((c) => c.id !== id));
    },
  };
}
