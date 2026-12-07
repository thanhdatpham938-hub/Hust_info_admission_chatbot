// Cột lịch sử (PLAN - Frontend 5.5): ≥ 860px là cột trái cố định; < 860px là ngăn kéo phủ màn hình.
import type { HistoryGroup } from "@/lib/history";
import { BubbleIcon, CloseIcon, PlusIcon } from "@/components/Icons";

interface Props {
  groups: HistoryGroup[];
  activeId: string;
  open: boolean; // chỉ có tác dụng ở màn hẹp
  onClose: () => void;
  onNew: () => void;
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
}

export function HistorySidebar({ groups, activeId, open, onClose, onNew, onOpen, onDelete }: Props) {
  return (
    <nav
      aria-label="Lịch sử trò chuyện"
      className={`${open ? "fixed inset-0 z-30 flex" : "hidden"} flex-col gap-4 overflow-y-auto border-r border-line bg-soft px-3.5 py-4 shadow-[4px_0_16px_rgba(142,11,34,0.06)] chat:static chat:z-auto chat:flex chat:w-[272px] chat:flex-none`}
    >
      <div className="flex items-center gap-2 chat:hidden">
        <span className="flex-1 px-3 text-base font-extrabold">Hút con</span>
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng lịch sử"
          className="flex size-11 cursor-pointer items-center justify-center rounded-full border-[1.5px] border-edge bg-white text-brand-dark"
        >
          <CloseIcon />
        </button>
      </div>
      <button
        type="button"
        onClick={onNew}
        className="flex min-h-12 flex-none cursor-pointer items-center justify-center gap-2 rounded-3xl bg-brand text-[15px] font-bold text-white shadow-brand"
      >
        <PlusIcon />
        <span>Cuộc trò chuyện mới</span>
      </button>
      <div className="flex flex-col gap-0.5 px-3">
        <h2 className="m-0 text-base font-extrabold">Lịch sử trò chuyện</h2>
        <span className="text-xs text-muted">Lưu trên trình duyệt này; xoá ở đây là xoá cả trên máy chủ.</span>
      </div>
      {groups.length === 0 && <p className="m-0 px-3 text-sm text-muted">Chưa có cuộc trò chuyện nào.</p>}
      {groups.map((g) => (
        <div key={g.label} className="flex flex-col gap-1">
          <h3 className="m-0 px-3 text-xs font-bold text-muted">{g.label}</h3>
          {g.items.map((c) => {
            const active = c.id === activeId;
            return (
              <div
                key={c.id}
                className={`group flex items-center rounded-xl ${active ? "bg-tint text-brand-dark shadow-chip" : "text-ink hover:bg-tint/60"}`}
              >
                <button
                  type="button"
                  onClick={() => onOpen(c.id)}
                  aria-current={active ? "true" : undefined}
                  className={`flex min-h-11 min-w-0 flex-1 cursor-pointer items-center gap-2.5 bg-transparent py-2 pl-3 text-left text-sm leading-snug ${active ? "font-bold" : "font-medium"}`}
                >
                  <span className="flex-none"><BubbleIcon /></span>
                  <span className="min-w-0 flex-1 truncate">{c.title}</span>
                </button>
                <button
                  type="button"
                  onClick={() => onDelete(c.id)}
                  aria-label={`Xoá "${c.title}"`}
                  className="mr-1 flex size-9 flex-none cursor-pointer items-center justify-center rounded-full text-muted opacity-100 hover:bg-white hover:text-brand-dark chat:opacity-0 chat:group-hover:opacity-100 chat:focus:opacity-100"
                >
                  <CloseIcon size={14} />
                </button>
              </div>
            );
          })}
        </div>
      ))}
    </nav>
  );
}
