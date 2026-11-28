"use client";
// Ô nhập (PLAN - Frontend 3.3): khoá gửi khi đang chờ (backend trả 409 nếu cùng thread) và khi quá tần suất (429).
import { useState, type FormEvent } from "react";

interface Props {
  busy: boolean;
  waitSeconds: number; // > 0: đang bị giới hạn tần suất
  onSend: (text: string) => void;
  onStop: () => void;
}

export function Composer({ busy, waitSeconds, onSend, onStop }: Props) {
  const [draft, setDraft] = useState("");
  const blocked = busy || waitSeconds > 0;

  function submit(e: FormEvent) {
    e.preventDefault();
    const q = draft.trim();
    if (!q || blocked) return;
    onSend(q);
    setDraft("");
  }

  return (
    <div className="flex flex-col gap-1.5">
      <form onSubmit={submit} className="m-0 flex items-center gap-2">
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          aria-label="Nhập câu hỏi cho Hút con"
          placeholder="Hỏi Hút con điều bạn muốn biết"
          maxLength={1000}
          className="h-12 min-w-0 flex-1 rounded-3xl border-[1.5px] border-field bg-white px-[18px] text-[15px] text-ink shadow-card outline-none placeholder:text-muted focus:border-brand"
        />
        {busy ? (
          <button
            type="button"
            onClick={onStop}
            aria-label="Dừng trả lời"
            className="flex size-12 flex-none cursor-pointer items-center justify-center rounded-full border-[1.5px] border-brand bg-white text-brand shadow-chip"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="5" y="5" width="14" height="14" rx="2.5" /></svg>
          </button>
        ) : (
          <button
            type="submit"
            aria-label="Gửi câu hỏi"
            disabled={blocked}
            className="flex size-12 flex-none cursor-pointer items-center justify-center rounded-full bg-brand text-white shadow-brand disabled:cursor-not-allowed disabled:opacity-50"
          >
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M4 12l16-8-6 16-3-7z" /></svg>
          </button>
        )}
      </form>
      {waitSeconds > 0 && (
        <span role="status" className="text-center text-xs font-semibold text-brand-dark">
          Bạn hỏi hơi nhanh, chờ {waitSeconds} giây rồi gửi tiếp nhé.
        </span>
      )}
    </div>
  );
}
