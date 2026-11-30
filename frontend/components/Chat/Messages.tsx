// Bong bóng tin nhắn (PLAN - Frontend 3.2, 5.1). Bot: avatar linh vật + nền hồng nhạt; người dùng: nền đỏ, góc phải.
import Image from "next/image";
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
