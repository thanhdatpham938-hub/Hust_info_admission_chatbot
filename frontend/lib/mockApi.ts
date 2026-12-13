// Chế độ mock (PLAN - Frontend 3.4): một `fetch` giả trả SSE đúng định dạng /api/chat/stream, có độ trễ.
// Không gọi backend, không tốn tiền OpenAI. Số liệu và văn bản lấy từ dữ liệu thật của dự án (CSV điểm chuẩn 2025,
// Quy chế đào tạo Điều 19), định dạng chép theo backend (render.sources_block, templates.ambiguous/off_topic).
// Lệnh thử lỗi: gõ "/429" (quá tần suất), "/loi" (lỗi giữa luồng), "/mang" (mất mạng).
import type { ChatRequest, ChatResponse, Metadata, Step } from "./types";

const TS_2025 =
  "https://ts.hust.edu.vn/tin-tuc/diem-chuan-cao-nhat-dh-bach-khoa-ha-noi-2025-29-39-diem-thpt-tuong-duong-93-96-diem-xttn-va-86-97-diem-tsa";
const QCDT =
  "https://ctt.hust.edu.vn/Upload/Nguy%E1%BB%85n%20Qu%E1%BB%91c%20%C4%90%E1%BA%A1t/files/DTDH_QDQC/Hoctap/QCDT_2025_5445_QD-DHBK.pdf";

const meta = (over: Partial<Metadata>): Metadata => ({
  intent: "ADMISSION_QUERY", language: "vi", error_code: null, fallback_reason: null, used_template: false, rewrites: 0,
  ...over,
});

const scoresAnswer = (code: string, name: string, rows: [string, string, string][]): ChatResponse => ({
  thread_id: "",
  answer:
    `Điểm chuẩn năm 2025 của ngành ${name} (${code}) theo từng phương thức [1]:\n\n` +
    "| Phương thức | Thang | Điểm |\n|---|---|---|\n" +
    rows.map((r) => `| ${r[0]} | ${r[1]} | ${r[2]} |`).join("\n") +
    `\n\nNguồn:\n[1] Bài công bố điểm chuẩn 2025 (ts.hust.edu.vn) — ${TS_2025}`,
  citations: [{ n: 1, title: "Bài công bố điểm chuẩn 2025 (ts.hust.edu.vn)", url: TS_2025, location: null }],
  clarification: null,
  // Câu gợi ý như backend (app/graph/followups.py): sau điểm chuẩn gợi ý học phí, tổ hợp, chỉ tiêu
  suggestions: [`Học phí ngành ${code}?`, `Tổ hợp môn xét tuyển ngành ${code}?`, `Chỉ tiêu ngành ${code}?`],
  metadata: meta({}),
});

const SCORES: Record<string, ChatResponse> = {
  IT1: scoresAnswer("IT1", "CNTT: Khoa học Máy tính", [
    ["Xét tuyển theo điểm thi tốt nghiệp THPT", "30", "29,19"],
    ["Xét tuyển theo chứng chỉ quốc tế", "100", "90,61"],
    ["Xét tuyển theo hồ sơ năng lực kết hợp phỏng vấn", "100", "93,92"],
    ["Xét tuyển theo điểm thi Đánh giá tư duy (TSA)", "100", "83,39"],
  ]),
  TE1: scoresAnswer("TE1", "Kỹ thuật Ô tô", [
    ["Xét tuyển theo điểm thi tốt nghiệp THPT", "30", "27,03"],
    ["Xét tuyển theo chứng chỉ quốc tế", "100", "69,12"],
    ["Xét tuyển theo hồ sơ năng lực kết hợp phỏng vấn", "100", "64,13"],
    ["Xét tuyển theo điểm thi Đánh giá tư duy (TSA)", "100", "67,74"],
  ]),
  "TE-E2": scoresAnswer("TE-E2", "Kỹ thuật Ô tô (CT tiên tiến)", [
    ["Xét tuyển theo điểm thi tốt nghiệp THPT", "30", "25,18"],
    ["Xét tuyển theo chứng chỉ quốc tế", "100", "55,72"],
    ["Xét tuyển theo hồ sơ năng lực kết hợp phỏng vấn", "100", "55,47"],
    ["Xét tuyển theo điểm thi Đánh giá tư duy (TSA)", "100", "60,12"],
  ]),
};

const WARNING_TEXT =
  "Theo Quy chế đào tạo, kết quả học tập được đánh giá vào cuối mỗi học kỳ chính để xác định mức cảnh báo học tập [1]:\n\n" +
  "- Nâng **một mức** nếu số tín chỉ không đạt trong học kỳ lớn hơn 8.\n" +
  "- Nâng **hai mức** nếu số tín chỉ không đạt lớn hơn 16, hoặc tự ý bỏ học, không đăng ký học tập.\n" +
  "- Áp dụng **mức 3** nếu số tín chỉ nợ đọng từ đầu khóa lớn hơn 24.\n\n" +
  "Không xét cảnh báo học tập với học kỳ hè [1].";
const WARNING: ChatResponse = {
  thread_id: "",
  answer: `${WARNING_TEXT}\n\nNguồn:\n[1] Quy chế đào tạo trình độ đại học — Điều 19. Cảnh báo học tập và buộc thôi học — ${QCDT}`,
  citations: [{ n: 1, title: "Quy chế đào tạo trình độ đại học", url: QCDT, location: "Điều 19. Cảnh báo học tập và buộc thôi học" }],
  clarification: null,
  metadata: meta({ intent: "REGULATION_QUERY", rewrites: 1 }),
};

const CAR_CHOICES = [
  { code: "TE-E2", name: "Kỹ thuật Ô tô (CT tiên tiến)" },
  { code: "TE1", name: "Kỹ thuật Ô tô" },
];
const AMBIGUOUS: ChatResponse = {
  thread_id: "",
  answer:
    "\"kỹ thuật ô tô\" có thể là một trong các ngành sau, bạn muốn hỏi cái nào?\n" +
    CAR_CHOICES.map((c, i) => `${i + 1}. ${c.code} – ${c.name}`).join("\n") +
    "\nBạn có thể bấm chọn, gõ mã hoặc số thứ tự.",
  citations: [],
  clarification: {
    mention: "kỹ thuật ô tô",
    choices: CAR_CHOICES,
    // như backend templates.clarify_prompt: câu hỏi lại không kèm danh sách
    prompt: "\"kỹ thuật ô tô\" có thể là một trong các ngành sau, bạn muốn hỏi cái nào?\nBạn có thể bấm chọn, gõ mã hoặc số thứ tự.",
  },
  metadata: meta({ intent: "CLARIFICATION_NEEDED" }),
};

const IT1_PAGE = "https://ts.hust.edu.vn/training-cate/nganh-dao-tao-dai-hoc/cntt-khoa-hoc-may-tinh";
const TUITION: ChatResponse = {
  thread_id: "",
  answer:
    "Học phí năm 2026 của ngành CNTT: Khoa học Máy tính (IT1, chương trình chuẩn) là **28 - 40 triệu đồng/năm** [1].\n\n" +
    `Nguồn:\n[1] Trang giới thiệu ngành trên ts.hust.edu.vn, mục Thông tin nhanh (IT1) — ${IT1_PAGE}`,
  citations: [{ n: 1, title: "Trang giới thiệu ngành trên ts.hust.edu.vn, mục Thông tin nhanh (IT1)", url: IT1_PAGE, location: null }],
  clarification: null,
  suggestions: ["Điểm chuẩn ngành IT1?", "Tổ hợp môn xét tuyển ngành IT1?"],
  metadata: meta({}),
};

const TS_2026 = "https://ts.hust.edu.vn/tin-tuc/thong-tin-tuyen-sinh-dai-hoc-chinh-quy-nam-2026";
const IELTS: ChatResponse = {
  thread_id: "",
  answer:
    "Theo bảng quy đổi chứng chỉ ngoại ngữ năm 2026, IELTS Academic 6.5 [1]:\n\n" +
    "| Chứng chỉ | Mức | Điểm quy đổi (thang 10) | Điểm thưởng |\n|---|---|---|---|\n" +
    "| IELTS Academic | 6.5 | 9,5 | 4 |\n\n" +
    `Nguồn:\n[1] Thông tin tuyển sinh đại học chính quy năm 2026 (ts.hust.edu.vn) — ${TS_2026}`,
  citations: [{ n: 1, title: "Thông tin tuyển sinh đại học chính quy năm 2026 (ts.hust.edu.vn)", url: TS_2026, location: null }],
  clarification: null,
  metadata: meta({}),
};

const OFF_TOPIC: ChatResponse = {
  thread_id: "",
  answer:
    "Mình là Hút con, trợ lý tra cứu tuyển sinh và học vụ của Đại học Bách khoa Hà Nội, nên chỉ trả lời các câu về " +
    "điểm chuẩn, chỉ tiêu, học phí, ngành học, quy đổi chứng chỉ ngoại ngữ, quy chế đào tạo. Bạn thử hỏi mình, ví dụ:\n" +
    "- Điểm chuẩn ngành IT1 năm 2025?\n- Học phí ngành Khoa học máy tính?",
  citations: [],
  clarification: null,
  metadata: meta({ intent: "GENERAL_OFF_TOPIC", fallback_reason: "off_topic", used_template: true }),
};

type Frame = [event: string, data: object];

const fold = (s: string) => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");

/** Kịch bản sự kiện cho một câu hỏi (không kể meta, done). null = trả lỗi HTTP. */
function script(req: ChatRequest): Frame[] {
  const q = fold(req.message);
  const status = (...steps: Step[]): Frame[] => steps.map((step) => ["status", { step }]);
  // Mã lượt như backend khi bật log: để chế độ mock cũng hiện nút 👍👎
  const final = (r: ChatResponse): Frame => ["final", { ...r, thread_id: req.thread_id, turn_id: crypto.randomUUID() }];

  if (req.choice && SCORES[req.choice]) return [...status("searching", "writing", "checking"), final(SCORES[req.choice])];
  if (q.startsWith("/loi")) return [...status("routing"), ["error", {
    error_code: "INTERNAL_ERROR", message: "Lỗi hệ thống",
    answer: "Xin lỗi, hệ thống đang gặp sự cố. Bạn thử lại sau nhé. / Sorry, something went wrong. Please try again later.",
  }]];
  if (/o to/.test(q)) return [...status("routing", "searching"), final(AMBIGUOUS)];
  if (/canh bao|hoc vu|quy che/.test(q)) {
    const words = WARNING_TEXT.split(/(?<= )/);
    const draft = words.slice(0, 12).map((w): Frame => ["token", { text: w }]);
    return [
      ...status("routing", "searching", "writing"), ...draft,
      ["replace", { reason: "verify_failed" }],          // giả lượt bị verify loại một lần để thấy hiệu ứng xoá chữ
      ...words.map((w): Frame => ["token", { text: w }]),
      ...status("checking"), final(WARNING),
    ];
  }
  if (/hoc phi/.test(q)) return [...status("routing", "searching", "writing", "checking"), final(TUITION)];
  if (/ielts|quy doi|chung chi/.test(q)) return [...status("routing", "searching", "writing", "checking"), final(IELTS)];
  if (/it1|khoa hoc may tinh|diem chuan/.test(q)) return [...status("routing", "searching", "writing", "checking"), final(SCORES.IT1)];
  return [...status("routing"), final(OFF_TOPIC)];
}

const sse = (event: string, data: object) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;
const sleep = (ms: number, signal?: AbortSignal | null) =>
  new Promise<void>((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException("aborted", "AbortError"));
    const t = setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => { clearTimeout(t); reject(new DOMException("aborted", "AbortError")); });
  });

export function createMockFetch({ delayMs = 350 }: { delayMs?: number } = {}): typeof fetch {
  return (async (_url: string | URL | Request, init?: RequestInit) => {
    if (init?.method === "DELETE") return new Response(null, { status: 204 }); // B08: xoá hội thoại luôn thành công
    if (String(_url).endsWith("/api/feedback")) return new Response(null, { status: 204 }); // 👍👎 luôn nhận
    const req = JSON.parse(String(init?.body)) as ChatRequest;
    const signal = init?.signal;
    await sleep(delayMs / 2, signal);
    const q = fold(req.message);
    if (q.startsWith("/mang")) throw new TypeError("Failed to fetch");
    if (q.startsWith("/429")) {
      return new Response(
        JSON.stringify({ error_code: "RATE_LIMITED", message: "Bạn gửi quá 20 câu mỗi phút, thử lại sau 20 giây." }),
        { status: 429, headers: { "Retry-After": "20" } },
      );
    }
    const frames: Frame[] = [["meta", { thread_id: req.thread_id }], ...script(req), ["done", {}]];
    const enc = new TextEncoder();
    const body = new ReadableStream<Uint8Array>({
      async start(c) {
        try {
          for (const [event, data] of frames) {
            // token đến nhanh (giống LLM), các bước khác chậm (giống tra dữ liệu)
            await sleep(event === "token" ? delayMs / 10 : delayMs, signal);
            c.enqueue(enc.encode(sse(event, data)));
          }
          c.close();
        } catch (e) {
          c.error(e);
        }
      },
    });
    return new Response(body, { status: 200, headers: { "Content-Type": "text/event-stream" } });
  }) as typeof fetch;
}
