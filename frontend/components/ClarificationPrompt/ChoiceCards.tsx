// Thẻ lựa chọn khi bot hỏi lại (PLAN - Frontend 5.4): kiểu thẻ "nhãn / giá trị" của bản mẫu, dòng trên là mã.
import type { Choice, Clarification } from "@/lib/types";

interface Props {
  clarification: Clarification;
  active: boolean; // chỉ tin bot cuối, khi không chờ (activeChoicesId)
  onPick: (c: Choice) => void;
}

export function ChoiceCards({ clarification, active, onPick }: Props) {
  return (
    <div role="group" aria-label={`Chọn ngành cho "${clarification.mention}"`} className="grid gap-2 sm:grid-cols-2">
      {clarification.choices.map((c, i) => (
        <button
          key={c.code}
          type="button"
          disabled={!active}
          onClick={() => onPick(c)}
          className="flex min-h-11 cursor-pointer flex-col items-start gap-0.5 rounded-xl border border-edge bg-white px-3 py-2.5 text-left shadow-chip transition enabled:hover:border-brand enabled:hover:bg-tint disabled:cursor-default disabled:opacity-55 disabled:shadow-none"
        >
          <span className="text-[13px] font-semibold text-brand-dark">
            {i + 1} · {c.code}
          </span>
          <span className="text-[15px] font-bold leading-snug">{c.name}</span>
        </button>
      ))}
    </div>
  );
}
