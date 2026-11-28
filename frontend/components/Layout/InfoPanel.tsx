// Cột phải ≥ 1180px (PLAN - Frontend Q6 A): phạm vi dữ liệu (chữ viết sẵn, không có con số tuyển sinh),
// kênh chính thức, phiên bản dữ liệu từ /api/health. Hotline để sau cùng N12.
import { OFFICIAL_URL, type ApiMode } from "@/lib/config";
import { LinkIcon } from "@/components/Icons";

const SCOPE = [
  "Điểm chuẩn 2024–2026 theo từng phương thức",
  "Chỉ tiêu, phương thức xét tuyển 2025–2026",
  "Tổ hợp môn theo ngành năm 2026",
  "Học phí theo ngành và theo tín chỉ",
  "Quy đổi chứng chỉ ngoại ngữ (IELTS, TOEFL…)",
  "Quy chế đào tạo, sổ tay sinh viên",
  "Thông tin các Trường, Khoa",
];

/** Trạng thái máy chủ theo /api/health (chỉ ở chế độ live). Tách "đang kiểm tra" khỏi "không kết nối được". */
export type ServerState = { state: "checking" } | { state: "down" } | { state: "ok"; version: string | null };

function serverNote(mode: ApiMode, server: ServerState): string {
  if (mode === "mock") return "Chế độ thử (mock): câu trả lời ghi sẵn, không gọi máy chủ.";
  if (server.state === "checking") return "Đang kiểm tra máy chủ…";
  if (server.state === "down") return "Không kết nối được máy chủ. Câu hỏi có thể chưa được trả lời.";
  return server.version ? `Dữ liệu phiên bản ${server.version}.` : "Máy chủ đang chạy.";
}

export function InfoPanel({ mode, server }: { mode: ApiMode; server: ServerState }) {
  return (
    <aside
      aria-label="Thông tin"
      className="hidden w-[300px] flex-none flex-col gap-5 overflow-y-auto border-l border-line bg-soft p-4 shadow-[-4px_0_16px_rgba(142,11,34,0.06)] wide:flex"
    >
      <section className="flex flex-col gap-2">
        <h2 className="m-0 text-base font-extrabold">Hút con trả lời được gì?</h2>
        <ul className="m-0 flex list-none flex-col gap-1.5 rounded-[14px] border border-edge bg-white p-3.5 text-sm leading-snug shadow-card">
          {SCOPE.map((s) => (
            <li key={s} className="flex gap-2">
              <span className="mt-[7px] size-1.5 flex-none rounded-full bg-brand" aria-hidden="true" />
              {s}
            </li>
          ))}
        </ul>
        <p className="m-0 text-[13px] leading-snug text-muted">
          Mọi con số lấy từ dữ liệu chính thức của nhà trường và có ghi nguồn. Lịch thi, thông báo mới nhất: xem trang tuyển sinh.
        </p>
      </section>

      <section className="flex flex-col gap-2 rounded-[18px] bg-tint p-4 shadow-card">
        <h2 className="m-0 text-base font-extrabold">Kênh chính thức</h2>
        <p className="m-0 text-sm leading-relaxed">Thông báo tuyển sinh, lịch thi và tin mới nhất của Đại học Bách khoa Hà Nội.</p>
        <a
          href={OFFICIAL_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="flex min-h-11 items-center justify-center gap-2 rounded-full bg-brand text-sm font-bold text-white no-underline hover:bg-brand-dark hover:text-white"
        >
          ts.hust.edu.vn <LinkIcon />
        </a>
      </section>

      <p className={`m-0 mt-auto text-xs ${server.state === "down" && mode === "live" ? "font-semibold text-brand-dark" : "text-muted"}`}>
        {serverNote(mode, server)}
      </p>
    </aside>
  );
}
