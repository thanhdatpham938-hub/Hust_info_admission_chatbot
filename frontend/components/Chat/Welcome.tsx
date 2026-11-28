// Màn chào (bản mẫu: hình cổng parabol trên web, linh vật trên di động) + 4 thẻ gợi ý.
import Image from "next/image";
import { SUGGESTIONS, type Suggestion } from "@/lib/suggestions";
import { SuggestionGlyph } from "@/components/Icons";

export function Welcome({ onAsk, disabled }: { onAsk: (q: string) => void; disabled: boolean }) {
  return (
    <div className="flex flex-col gap-4">
      <Image
        src="/hero.svg"
        alt="Học sinh vui vẻ trước cổng parabol, hai bên là hàng cây đỏ"
        width={800}
        height={440}
        priority
        unoptimized
        className="hidden h-auto w-[min(460px,100%)] self-center chat:block"
      />
      <Image
        src="/mascot.svg"
        alt="Linh vật Hút con đang vẫy tay"
        width={168}
        height={168}
        unoptimized
        className="mt-4 size-[168px] self-center chat:hidden"
      />
      <div className="flex flex-col gap-1.5 text-center">
        <h2 className="m-0 text-2xl leading-[1.35] font-extrabold chat:text-[30px]">
          Chào bạn, mình là <span className="text-brand">Hút con</span>!
        </h2>
        <p className="m-0 text-[15px] leading-[1.55] text-muted chat:text-[17px] chat:leading-relaxed">
          Bạn đang mơ về Bách khoa? Hỏi mình về điểm chuẩn, học phí, quy đổi chứng chỉ hay quy chế đào tạo nhé.
        </p>
      </div>
      <div className="grid grid-cols-2 gap-2.5 chat:grid-cols-[repeat(auto-fit,minmax(150px,1fr))]">
        {SUGGESTIONS.map((s: Suggestion) => (
          <button
            key={s.label}
            type="button"
            disabled={disabled}
            onClick={() => onAsk(s.question)}
            className="flex cursor-pointer flex-col items-start gap-2 rounded-2xl border-[1.5px] border-edge bg-white p-3.5 text-left text-sm leading-snug font-semibold text-ink shadow-card transition enabled:hover:border-brand disabled:cursor-not-allowed disabled:opacity-50"
          >
            <span className="text-brand"><SuggestionGlyph icon={s.icon} /></span>
            <span>{s.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

/** Hàng câu gợi ý nhanh dưới ô nhập khi đang trò chuyện. */
export function QuickChips({ onAsk, disabled }: { onAsk: (q: string) => void; disabled: boolean }) {
  return (
    <div className="flex gap-2 overflow-x-auto px-1 pt-0.5 pb-2">
      {SUGGESTIONS.map((s) => (
        <button
          key={s.label}
          type="button"
          disabled={disabled}
          onClick={() => onAsk(s.question)}
          className="min-h-11 flex-none cursor-pointer rounded-full border-[1.5px] border-edge bg-white px-4 text-sm font-semibold whitespace-nowrap text-brand-dark shadow-chip disabled:cursor-not-allowed disabled:opacity-50"
        >
          {s.label}
        </button>
      ))}
    </div>
  );
}
