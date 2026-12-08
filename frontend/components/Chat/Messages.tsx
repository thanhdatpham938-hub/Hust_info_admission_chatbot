// Bong bóng tin nhắn (PLAN - Frontend 3.2, 5.1). Bot: avatar linh vật + nền hồng nhạt; người dùng: nền đỏ, góc phải.
import Image from "next/image";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { BotMessage, Message } from "@/lib/chat";
import type { Choice, Feedback, FeedbackReason, Step } from "@/lib/types";
import { Markdown } from "@/components/Citation/Markdown";
import { ChoiceCards } from "@/components/ClarificationPrompt/ChoiceCards";

const STEP_LABEL: Record<Step, string> = {
  routing: "Đang đọc câu hỏi",
  searching: "Đang tra dữ liệu",
  writing: "Đang viết câu trả lời",
  checking: "Đang kiểm tra số liệu",
};

function StatusLine({ step }: { step: Step | null }) {
  return (
    <span role="status" className="flex items-center gap-2 text-sm font-medium text-muted">
      <span className="flex gap-1" aria-hidden="true">
        {[0, 150, 300].map((d) => (
          <span key={d} className="size-1.5 animate-bounce rounded-full bg-brand" style={{ animationDelay: `${d}ms` }} />
        ))}
      </span>
      {step ? `${STEP_LABEL[step]}…` : "Hút con đang nghĩ…"}
    </span>
  );
}

const RETRYABLE = new Set(["NETWORK_ERROR", "INTERNAL_ERROR"]);
// B07 (PLAN - B06 B07): lỗi OpenAI / DB trong graph về bằng `final` (HTTP 200, metadata.error_code), không qua `error`.
// INVALID_REQUEST không thử lại: gửi y nguyên vẫn sai.
const RETRYABLE_IN_GRAPH = new Set(["LLM_ERROR", "DATABASE_ERROR"]);

function retryable(m: BotMessage): boolean {
  if (m.error) return RETRYABLE.has(m.error.error_code);
  return !!m.metadata?.error_code && RETRYABLE_IN_GRAPH.has(m.metadata.error_code);
}

// Nút sao chép (PLAN - Tinh nang con thieu (v1), 3.2): chép nguyên văn markdown kể cả khối Nguồn (dán vào Zalo,
// Word vẫn đọc được). Không có navigator.clipboard (trang http thường, trình duyệt cũ) thì ẩn nút; lúc render ở máy
// chủ coi như không có (getServerSnapshot) để không lệch hydrate.
const COPIED_MS = 2000;
const noSubscribe = () => () => {};
const hasClipboard = () => typeof navigator !== "undefined" && !!navigator.clipboard?.writeText;

function CopyButton({ text }: { text: string }) {
  const supported = useSyncExternalStore(noSubscribe, hasClipboard, () => false);
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );
  if (!supported) return null;

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      return; // trình duyệt từ chối (không có quyền): giữ nguyên nút, không báo sai là đã chép
    }
    setCopied(true);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => setCopied(false), COPIED_MS);
  }

  return (
    <button
      type="button"
      onClick={copy}
      aria-label={copied ? "Đã chép" : "Sao chép câu trả lời"}
      className="flex min-h-8 cursor-pointer items-center gap-1.5 self-start rounded-full px-2 text-[13px] font-medium text-muted hover:bg-white hover:text-brand-dark"
    >
      {copied ? (
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12l5 5 9-10" /></svg>
      ) : (
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2" /><path d="M5 15V5a2 2 0 0 1 2-2h10" /></svg>
      )}
      {copied ? "Đã chép" : "Sao chép"}
    </button>
  );
}

// Chỉ tin trả lời xong và trọn vẹn: không ở tin đang chờ, đã dừng giữa chừng, lỗi (cả lỗi LLM/DB trong graph),
// hỏi lại có thẻ chọn (chép câu hỏi lại không có ích).
function copyable(m: BotMessage): boolean {
  return !m.pending && !m.stopped && !m.error && !m.metadata?.error_code && !!m.text && !m.clarification?.choices.length;
}

type SendFeedback = (botId: string, turnId: string, fb: Feedback) => Promise<boolean>;

// Lý do khi bấm 👎 (anh duyệt Q3 đợt 4); mã khớp FeedbackReason ở backend
const REASONS: [FeedbackReason, string][] = [
  ["sai_thong_tin", "Sai thông tin"], ["khong_dung_y", "Không đúng ý câu hỏi"],
  ["thieu_thong_tin", "Thiếu thông tin"], ["khac", "Khác"],
];
const MAX_COMMENT = 500; // khớp MAX_COMMENT_CHARS ở backend

const thumb = (down: boolean) => (
  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className={down ? "rotate-180" : ""}>
    <path d="M7 10v11H4V10h3zM7 10l4-8a2 2 0 0 1 2 2v4h5.5a2 2 0 0 1 2 2.3l-1.4 8A2 2 0 0 1 17.1 21H7" />
  </svg>
);

/** 👍👎 + góp ý (PLAN Đợt 4 bước C). 👍 gửi ngay. 👎 ghi nhận ngay rồi mở khung lý do + ô viết thêm (không bắt buộc);
 *  "Gửi" ghi đè cùng lượt (backend upsert theo turn_id). Lựa chọn đã gửi lưu ở tin (m.feedback) nên mở lại vẫn thấy. */
function FeedbackBar({ m, turnId, onFeedback }: { m: BotMessage; turnId: string; onFeedback: SendFeedback }) {
  const [rating, setRating] = useState(m.feedback?.rating);
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<FeedbackReason | undefined>(m.feedback?.reason);
  const [comment, setComment] = useState(m.feedback?.comment ?? "");
  const [status, setStatus] = useState<"idle" | "sent" | "error">("idle");

  async function send(fb: Feedback) {
    const ok = await onFeedback(m.id, turnId, fb);
    setStatus(ok ? "sent" : "error");
    if (ok) setRating(fb.rating);
    return ok;
  }

  async function down() {
    setStatus("idle");
    // Đã 👎 rồi (review đợt 4): chỉ mở lại khung, KHÔNG gửi {rating:"down"} trống — sẽ xoá lý do / góp ý đã gửi
    if (rating === "down") return setOpen(true);
    if (await send({ rating: "down" })) setOpen(true);
  }

  async function submit() {
    const text = comment.trim();
    if (await send({ rating: "down", ...(reason && { reason }), ...(text && { comment: text }) })) setOpen(false);
  }

  const btn = "flex min-h-8 min-w-8 cursor-pointer items-center justify-center rounded-full px-2 text-muted hover:bg-white hover:text-brand-dark aria-pressed:text-brand";
  return (
    <>
      <button type="button" aria-label="Hữu ích" aria-pressed={rating === "up"} className={btn}
        onClick={() => { setOpen(false); void send({ rating: "up" }); }}>{thumb(false)}</button>
      <button type="button" aria-label="Chưa tốt" aria-pressed={rating === "down"} className={btn}
        onClick={() => void down()}>{thumb(true)}</button>
      {status === "sent" && !open && <span role="status" className="text-[13px] text-muted">Cảm ơn bạn đã góp ý</span>}
      {status === "error" && <span role="status" className="text-[13px] text-brand-dark">Chưa gửi được góp ý</span>}
      {open && (
        <div className="flex basis-full flex-col gap-2 rounded-xl bg-white p-3">
          <span className="text-[13px] font-semibold">Câu trả lời chưa tốt ở đâu?</span>
          <div className="flex flex-wrap gap-1.5">
            {REASONS.map(([code, label]) => (
              <button key={code} type="button" aria-pressed={reason === code} onClick={() => setReason(code)}
                className="min-h-9 cursor-pointer rounded-full border-[1.5px] border-edge px-3 text-[13px] font-medium aria-pressed:border-brand aria-pressed:text-brand-dark">
                {label}
              </button>
            ))}
          </div>
          <textarea value={comment} maxLength={MAX_COMMENT} rows={2} onChange={(e) => setComment(e.target.value)}
            aria-label="Góp ý thêm (không bắt buộc)" placeholder="Góp ý thêm (không bắt buộc)"
            className="resize-none rounded-lg border-[1.5px] border-edge p-2 text-[14px]" />
          <button type="button" onClick={() => void submit()}
            className="min-h-9 cursor-pointer self-end rounded-full bg-brand px-4 text-sm font-semibold text-white">
            Gửi
          </button>
        </div>
      )}
    </>
  );
}

interface BotProps {
  m: BotMessage;
  choicesActive: boolean;
  canRetry: boolean;
  onPick: (c: Choice) => void;
  onRetry: () => void;
  onFeedback?: SendFeedback;
}

function BotBubble({ m, choicesActive, canRetry, onPick, onRetry, onFeedback }: BotProps) {
  const failed = !!m.error;
  return (
    <div className="flex items-start gap-2">
      <Image src="/mascot.svg" alt="Hút con" width={36} height={36} className="size-9 flex-none" unoptimized />
      <div
        className={`flex min-w-0 flex-1 flex-col gap-2.5 rounded-[4px_18px_18px_18px] px-3.5 py-3 text-[15px] leading-[1.55] shadow-card ${
          failed ? "border-[1.5px] border-edge bg-white" : "bg-bot"
        }`}
      >
        {/* Hỏi lại: backend gửi prompt (câu hỏi không kèm danh sách) để thẻ không lặp lại danh sách đánh số */}
        {m.clarification?.prompt ? (
          <Markdown text={m.clarification.prompt} citations={[]} />
        ) : (
          m.text && <Markdown text={m.text} citations={m.citations} />
        )}
        {m.pending && <StatusLine step={m.step} />}
        {m.stopped && <span className="text-[13px] italic text-muted">Đã dừng.</span>}
        {m.clarification && m.clarification.choices.length > 0 && (
          <ChoiceCards clarification={m.clarification} active={choicesActive} onPick={onPick} />
        )}
        {copyable(m) && (
          <div className="flex flex-wrap items-center gap-1">
            <CopyButton text={m.text} />
            {m.turnId && onFeedback && <FeedbackBar m={m} turnId={m.turnId} onFeedback={onFeedback} />}
          </div>
        )}
        {retryable(m) && canRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="min-h-11 cursor-pointer self-start rounded-full border-[1.5px] border-brand bg-white px-4 text-sm font-semibold text-brand-dark shadow-chip"
          >
            Thử lại
          </button>
        )}
      </div>
    </div>
  );
}

interface ListProps {
  messages: Message[];
  activeChoicesId: string | null;
  busy: boolean;
  onPick: (c: Choice) => void;
  onRetry: (question: string, choice: string | null) => void;
  onAsk?: (question: string) => void; // bấm thẻ câu gợi ý: gửi luôn (anh chốt Q5 đợt 4)
  askDisabled?: boolean; // đang chờ hết giới hạn 429: khoá thẻ gợi ý (như thẻ ở màn chào)
  onFeedback?: SendFeedback; // 👍👎; không truyền → không hiện nút
}

/** Câu gợi ý theo ngữ cảnh (PLAN Đợt 4 bước B): backend chọn, chỉ hiện dưới tin bot cuối khi không đang trả lời. */
function FollowUps({ questions, onAsk, disabled }: { questions: string[]; onAsk: (q: string) => void; disabled: boolean }) {
  return (
    <div className="flex flex-wrap gap-2 pl-11">
      {questions.map((q) => (
        <button
          key={q}
          type="button"
          disabled={disabled}
          onClick={() => onAsk(q)}
          className="min-h-11 cursor-pointer rounded-full border-[1.5px] border-edge bg-white px-4 text-left text-sm font-semibold text-brand-dark shadow-chip transition enabled:hover:border-brand disabled:cursor-not-allowed disabled:opacity-50"
        >
          {q}
        </button>
      ))}
    </div>
  );
}

export function MessageList({ messages, activeChoicesId, busy, onPick, onRetry, onAsk, askDisabled = false, onFeedback }: ListProps) {
  const last = messages.at(-1);
  const followUps = !busy && onAsk && last?.role === "bot" ? (last.suggestions ?? []) : [];
  return (
    <>
      {messages.map((m, i) =>
        m.role === "user" ? (
          <div
            key={m.id}
            className="max-w-[82%] self-end whitespace-pre-wrap break-words rounded-[18px_18px_4px_18px] bg-brand px-[15px] py-[11px] text-[15px] leading-normal text-white shadow-brand"
          >
            {m.text}
          </div>
        ) : (
          <BotBubble
            key={m.id}
            m={m}
            choicesActive={m.id === activeChoicesId}
            canRetry={!busy && i === messages.length - 1}
            onPick={onPick}
            onFeedback={onFeedback}
            onRetry={() => {
              const q = messages[i - 1];
              if (q?.role === "user") onRetry(q.text, q.choice ?? null);
            }}
          />
        ),
      )}
      {followUps.length > 0 && onAsk && <FollowUps questions={followUps} onAsk={onAsk} disabled={askDisabled} />}
    </>
  );
}
