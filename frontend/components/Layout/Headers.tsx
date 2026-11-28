// Header theo bề rộng (PLAN - Frontend 5.2): < 860px nền đỏ kiểu di động; ≥ 860px nền trắng, viền đỏ, logo HUST.
import Image from "next/image";
import { OFFICIAL_URL } from "@/lib/config";
import { LinkIcon, MenuIcon, ResetIcon } from "@/components/Icons";

export function HeaderNarrow({ onHistory, onNew }: { onHistory: () => void; onNew: () => void }) {
  return (
    <header className="flex items-center gap-3 bg-brand px-4 py-3 text-white chat:hidden">
      <button
        type="button"
        onClick={onHistory}
        aria-label="Mở lịch sử trò chuyện"
        className="flex size-11 flex-none cursor-pointer items-center justify-center rounded-full bg-brand-dark text-white"
      >
        <MenuIcon />
      </button>
      <div className="flex size-12 flex-none items-center justify-center rounded-full bg-white">
        <Image src="/mascot.svg" alt="" width={44} height={44} unoptimized />
      </div>
      <div className="flex min-w-0 flex-1 flex-col">
        <span className="text-lg leading-tight font-extrabold">Hút con</span>
        <span className="truncate text-[13px] leading-snug">Bạn đồng hành tuyển sinh Bách khoa</span>
      </div>
      <button
        type="button"
        onClick={onNew}
        aria-label="Trò chuyện lại từ đầu"
        className="flex size-11 flex-none cursor-pointer items-center justify-center rounded-full bg-brand-dark text-white"
      >
        <ResetIcon />
      </button>
    </header>
  );
}

export function HeaderWide() {
  return (
    <header className="relative z-10 hidden items-center justify-between gap-3 border-t-[6px] border-b border-t-brand border-b-line bg-white px-6 py-3 shadow-header chat:flex">
      <div className="flex items-center gap-3">
        <Image src="/logo-hust.webp" alt="Logo Đại học Bách khoa Hà Nội" width={34} height={50} className="h-12 w-auto" priority />
        <div className="flex flex-col">
          <span className="text-xl leading-tight font-extrabold text-brand">Hút con</span>
          <span className="text-[13px] leading-snug text-muted">Trợ lý tuyển sinh · Đại học Bách khoa Hà Nội</span>
        </div>
      </div>
      <a
        href={OFFICIAL_URL}
        target="_blank"
        rel="noopener noreferrer"
        className="flex min-h-11 items-center gap-2 rounded-full bg-brand px-5 text-sm font-bold text-white no-underline hover:bg-brand-dark hover:text-white"
      >
        Cổng tuyển sinh <LinkIcon />
      </a>
    </header>
  );
}
