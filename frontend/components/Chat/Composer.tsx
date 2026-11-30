"use client";
// Ô nhập (PLAN - Frontend 3.3): khoá gửi khi đang chờ (backend trả 409 nếu cùng thread) và khi quá tần suất (429).
// Nhiều dòng + B11 (PLAN - Tinh nang con thieu (v1), 3.3): Enter gửi, Shift+Enter xuống dòng, không gửi khi bộ gõ
// đang ghép chữ; quá 1.000 ký tự (khớp prefilter backend) thì cắt và BÁO, không cắt lặng lẽ như maxLength.
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

const MAX_CHARS = 1000; // backend/app/graph/prefilter.py MAX_QUESTION_CHARS
const COUNTER_FROM = 800;
const MAX_HEIGHT_PX = 160; // ~6 dòng, quá thì cuộn trong ô
const fmt = (n: number) => n.toLocaleString("vi-VN");

interface Props {
  busy: boolean;
  waitSeconds: number; // > 0: đang bị giới hạn tần suất
  onSend: (text: string) => void;
  onStop: () => void;
}

export function Composer({ busy, waitSeconds, onSend, onStop }: Props) {
  const [draft, setDraft] = useState("");
  const [truncated, setTruncated] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);
  const blocked = busy || waitSeconds > 0;
  const count = Array.from(draft).length;

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto"; // co lại khi xoá bớt chữ
    el.style.height = `${Math.min(el.scrollHeight, MAX_HEIGHT_PX)}px`;
  }, [draft]);

  // Đếm và cắt theo ký tự thật (code point), như len() của Python ở backend: cắt theo UTF-16 làm vỡ đôi emoji,
  // nửa ký tự gửi lên làm backend lỗi mã hoá UTF-8 (review 2026-12-01).
  function change(value: string) {
    const chars = Array.from(value);
    const over = chars.length > MAX_CHARS;
    setTruncated(over);
    setDraft(over ? chars.slice(0, MAX_CHARS).join("") : value);
  }

  function send() {
    const q = draft.trim();
    if (!q || blocked) return;
    onSend(q);
    setDraft("");
    setTruncated(false);
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    send();
  }

  function keyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key !== "Enter" || e.shiftKey) return;
    // Bộ gõ tiếng Việt / IME: Enter lúc đang ghép chữ là để chốt chữ, không phải gửi (229 = trình duyệt cũ)
    if (e.nativeEvent.isComposing || e.keyCode === 229) return;
    e.preventDefault();
    send();
  }

  return (
    <div className="flex flex-col gap-1.5">
      <form onSubmit={submit} className="m-0 flex items-end gap-2">
        <textarea
          ref={box}
          rows={1}
          value={draft}
          onChange={(e) => change(e.target.value)}
          onKeyDown={keyDown}
          aria-label="Nhập câu hỏi cho Hút con"
          placeholder="Hỏi Hút con điều bạn muốn biết"
          className="max-h-40 min-h-12 min-w-0 flex-1 resize-none rounded-3xl border-[1.5px] border-field bg-white px-[18px] py-3 text-[15px] leading-normal text-ink shadow-card outline-none placeholder:text-muted focus:border-brand"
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
      {(truncated || count >= COUNTER_FROM) && (
        <div className="flex justify-end gap-3 px-3 text-xs">
          {truncated && (
            <span role="status" className="font-semibold text-brand-dark">
              Đã cắt còn {fmt(MAX_CHARS)} ký tự
            </span>
          )}
          {count >= COUNTER_FROM && (
            <span className={count >= MAX_CHARS ? "font-semibold text-brand-dark" : "text-muted"}>
              {fmt(count)}/{fmt(MAX_CHARS)}
            </span>
          )}
        </div>
      )}
      {waitSeconds > 0 && (
        <span role="status" className="text-center text-xs font-semibold text-brand-dark">
          Bạn hỏi hơi nhanh, chờ {waitSeconds} giây rồi gửi tiếp nhé.
        </span>
      )}
    </div>
  );
}
