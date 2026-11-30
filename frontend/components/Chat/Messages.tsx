// Bong bóng tin nhắn (PLAN - Frontend 3.2, 5.1). Bot: avatar linh vật + nền hồng nhạt; người dùng: nền đỏ, góc phải.
import Image from "next/image";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { BotMessage, Message } from "@/lib/chat";
import type { Choice, Step } from "@/lib/types";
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

interface BotProps {
  m: BotMessage;
  choicesActive: boolean;
  canRetry: boolean;
  onPick: (c: Choice) => void;
  onRetry: () => void;
}

function BotBubble({ m, choicesActive, canRetry, onPick, onRetry }: BotProps) {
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
        {copyable(m) && <CopyButton text={m.text} />}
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
}

export function MessageList({ messages, activeChoicesId, busy, onPick, onRetry }: ListProps) {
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
            onRetry={() => {
              const q = messages[i - 1];
              if (q?.role === "user") onRetry(q.text, q.choice ?? null);
            }}
          />
        ),
      )}
    </>
  );
}
