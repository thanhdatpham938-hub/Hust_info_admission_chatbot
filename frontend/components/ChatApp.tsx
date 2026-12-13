"use client";
// Ghép trang chat (PLAN - Frontend F6): reducer (lib/chat) + luồng sự kiện (lib/api) + lịch sử (lib/history).
// Mọi thứ phụ thuộc trình duyệt (crypto.randomUUID, localStorage, Date.now) chạy trong effect/handler, không lúc
// render: Next 16 bật cacheComponents sẽ báo lỗi build nếu gọi chúng khi prerender.
import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import { deleteThread, sendFeedback, streamChat } from "@/lib/api";
import { activeChoicesId, chatReducer, emptyChat } from "@/lib/chat";
import { API_MODE, API_URL, type ApiMode } from "@/lib/config";
import { createHistory, groupByDate, type Conversation } from "@/lib/history";
import { createMockFetch } from "@/lib/mockApi";
import type { Choice, Feedback } from "@/lib/types";
import { Composer } from "@/components/Chat/Composer";
import { MessageList } from "@/components/Chat/Messages";
import { QuickChips, Welcome } from "@/components/Chat/Welcome";
import { HeaderNarrow, HeaderWide } from "@/components/Layout/Headers";
import { HistorySidebar } from "@/components/Layout/HistorySidebar";
import { InfoPanel, type ServerState } from "@/components/Layout/InfoPanel";

interface Props {
  mode?: ApiMode;
  fetchImpl?: typeof fetch; // test truyền fetch giả; mặc định: mock hoặc fetch thật theo NEXT_PUBLIC_API_MODE
  baseUrl?: string;
}

const defaultFetch: typeof fetch = (...args) => fetch(...args);

type History = ReturnType<typeof createHistory>;

export function ChatApp({ mode = API_MODE, fetchImpl: given, baseUrl = API_URL }: Props) {
  const fetchImpl = useMemo(() => given ?? (mode === "mock" ? createMockFetch() : defaultFetch), [given, mode]);
  const [chat, dispatch] = useReducer(chatReducer, emptyChat(""));
  const [convs, setConvs] = useState<Conversation[]>([]);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [waitUntil, setWaitUntil] = useState(0);
  const [clock, setClock] = useState(0);
  const [server, setServer] = useState<ServerState>({ state: "checking" });
  const [notice, setNotice] = useState(""); // báo nhỏ dưới ô nhập (vd. xoá ở máy chủ không được)
  const history = useRef<History | null>(null);
  const ctrl = useRef<AbortController | null>(null);
  const list = useRef<HTMLDivElement>(null);
  const stick = useRef(true); // người dùng đang ở cuối danh sách: mới tự cuộn theo chữ mới

  // Mở trang: đọc lịch sử, tạo thread mới
  useEffect(() => {
    history.current = createHistory(localStorage);
    setConvs(history.current.list());
    setClock(Date.now());
    dispatch({ type: "load", threadId: crypto.randomUUID(), messages: [] });
    // Cập nhật đồng hồ mỗi phút: tab mở qua nửa đêm thì nhóm "Hôm nay" của lịch sử vẫn đúng
    const t = setInterval(() => setClock(Date.now()), 60_000);
    return () => clearInterval(t);
  }, []);

  // Phiên bản dữ liệu cho cột phải (live). /api/health không gọi OpenAI nên không tốn tiền.
  useEffect(() => {
    if (mode !== "live") return;
    fetchImpl(`${baseUrl}/api/health`)
      .then((r) => r.json())
      .then((b) => setServer(b.status === "ok" ? { state: "ok", version: b.dataset_version ?? null } : { state: "down" }))
      .catch(() => setServer({ state: "down" }));
  }, [mode, baseUrl, fetchImpl]);

  // Lượt xong thì lưu lịch sử (history.save tự bỏ lượt chưa xong và hội thoại chưa có câu trả lời)
  useEffect(() => {
    if (chat.busy || !chat.threadId || !history.current) return;
    history.current.save(chat.threadId, chat.messages);
    setConvs(history.current.list());
    setClock(Date.now());
  }, [chat.busy, chat.threadId, chat.messages]);

  // Đếm ngược khi bị giới hạn tần suất (429)
  useEffect(() => {
    if (waitUntil <= Date.now()) return;
    const t = setInterval(() => setClock(Date.now()), 1000);
    return () => clearInterval(t);
  }, [waitUntil]);
  const waitSeconds = Math.max(0, Math.ceil((waitUntil - clock) / 1000));

  // Cuộn xuống tin mới nhất, trừ khi người dùng đã kéo lên đọc câu cũ (mỗi token là một lần đổi messages)
  useEffect(() => {
    const el = list.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [chat.messages]);
  const onScroll = useCallback(() => {
    const el = list.current;
    if (el) stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  }, []);

  const ask = useCallback(
    async (text: string, choice: string | null = null) => {
      // Đang chờ, hoặc đang bị giới hạn tần suất: chặn ở đây cho MỌI chỗ gửi (ô nhập, thẻ gợi ý, thẻ lựa chọn, Thử lại)
      if (chat.busy || !chat.threadId || waitUntil > Date.now()) return;
      const c = new AbortController();
      ctrl.current = c;
      stick.current = true; // vừa gửi: cuộn xuống câu mới
      setNotice("");
      dispatch({ type: "send", userId: crypto.randomUUID(), botId: crypto.randomUUID(), text, choice });
      const req = { thread_id: chat.threadId, message: text, choice };
      for await (const ev of streamChat(req, { baseUrl, fetch: fetchImpl, signal: c.signal })) {
        if (c.signal.aborted) break; // đã dừng hoặc đã chuyển hội thoại: bỏ sự kiện còn lại
        dispatch({ type: "stream", event: ev });
        if (ev.event === "error" && ev.data.retry_after) {
          const t = Date.now();
          setClock(t);
          setWaitUntil(t + ev.data.retry_after * 1000);
        }
      }
    },
    [chat.busy, chat.threadId, waitUntil, baseUrl, fetchImpl],
  );

  const stop = useCallback(() => {
    ctrl.current?.abort();
    dispatch({ type: "abort" });
  }, []);

  const openConversation = useCallback(
    (id: string | null) => {
      ctrl.current?.abort();
      const conv = id ? history.current?.list().find((c) => c.id === id) : undefined;
      dispatch({ type: "load", threadId: conv?.id ?? crypto.randomUUID(), messages: conv?.messages ?? [] });
      setHistoryOpen(false);
    },
    [],
  );

  // B08: hỏi xác nhận; xoá ở máy trước (mất mạng vẫn xoá được), rồi xoá ở máy chủ (checkpoint + log).
  // Máy chủ lỗi: chỉ báo, máy chủ tự dọn hội thoại không dùng sau 30 ngày.
  const remove = useCallback(
    async (id: string) => {
      if (!window.confirm("Xoá cuộc trò chuyện này? Không khôi phục được.")) return;
      history.current?.remove(id);
      setConvs(history.current?.list() ?? []);
      if (id === chat.threadId) openConversation(null);
      setNotice("");
      if (!(await deleteThread(id, { baseUrl, fetch: fetchImpl }))) {
        setNotice("Chưa xoá được trên máy chủ; dữ liệu sẽ tự xoá sau 30 ngày.");
      }
    },
    [chat.threadId, openConversation, baseUrl, fetchImpl],
  );

  const pick = useCallback((c: Choice) => ask(`${c.code} – ${c.name}`, c.code), [ask]);
  // 👍👎 (PLAN Đợt 4 bước C): gửi được mới lưu vào tin (và lịch sử) — không báo "đã gửi" khi máy chủ chưa nhận
  const feedback = useCallback(
    async (botId: string, turnId: string, fb: Feedback) => {
      const ok = await sendFeedback({ thread_id: chat.threadId, turn_id: turnId, ...fb }, { baseUrl, fetch: fetchImpl });
      if (ok) dispatch({ type: "feedback", botId, feedback: fb });
      return ok;
    },
    [chat.threadId, baseUrl, fetchImpl],
  );
  const groups = useMemo(() => groupByDate(convs, clock), [convs, clock]);
  const chatting = chat.messages.length > 0;
  const blocked = chat.busy || waitSeconds > 0;
  const pad = "px-4 chat:px-[max(20px,calc((100%-820px)/2))]";

  return (
    <div className="flex h-dvh min-h-[560px] flex-col overflow-hidden bg-white font-sans text-ink">
      <HeaderNarrow onHistory={() => setHistoryOpen(true)} onNew={() => openConversation(null)} />
      <HeaderWide />
      <div className="flex min-h-0 flex-1">
        <HistorySidebar
          groups={groups}
          activeId={chat.threadId}
          open={historyOpen}
          onClose={() => setHistoryOpen(false)}
          onNew={() => openConversation(null)}
          onOpen={openConversation}
          onDelete={remove}
        />
        <main className="flex min-w-0 flex-1 flex-col">
          <div ref={list} onScroll={onScroll} aria-live="polite" className={`flex min-h-0 flex-1 flex-col gap-3.5 overflow-y-auto py-4 chat:py-5 ${pad}`}>
            {chatting ? (
              <MessageList
                messages={chat.messages}
                activeChoicesId={activeChoicesId(chat)}
                busy={chat.busy}
                onPick={pick}
                onRetry={(q, c) => ask(q, c)}
                onAsk={(q) => ask(q)}
                askDisabled={blocked}
                onFeedback={feedback}
              />
            ) : (
              <Welcome onAsk={(q) => ask(q)} disabled={blocked} />
            )}
          </div>
          <div className={`flex flex-col gap-2 pt-2.5 pb-3 ${pad}`}>
            {chatting && <QuickChips onAsk={(q) => ask(q)} disabled={blocked} />}
            <Composer busy={chat.busy} waitSeconds={waitSeconds} onSend={(q) => ask(q)} onStop={stop} />
            {notice && <span role="status" className="text-center text-xs text-brand-dark">{notice}</span>}
            <span className="text-center text-xs text-muted">Bản dùng thử. Hãy đối chiếu với thông báo chính thức của nhà trường.</span>
          </div>
        </main>
        <InfoPanel mode={mode} server={server} />
      </div>
    </div>
  );
}
