// Biểu tượng nét (lấy từ bản mẫu frontend_demo), dùng currentColor để đổi màu theo chữ.
import type { SuggestionIcon } from "@/lib/suggestions";

const base = {
  width: 24, height: 24, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor",
  strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true,
} as const;

export const PlusIcon = ({ size = 18 }) => (
  <svg {...base} width={size} height={size} strokeWidth={2.6}><path d="M12 5v14M5 12h14" /></svg>
);
export const ResetIcon = ({ size = 20 }) => (
  <svg {...base} width={size} height={size} strokeWidth={2.2}><path d="M3 12a9 9 0 1 0 3-6.7" /><path d="M3 4v5h5" /></svg>
);
export const BubbleIcon = ({ size = 18 }) => (
  <svg {...base} width={size} height={size}><path d="M21 12a8 8 0 0 1-8 8H4l2-3a8 8 0 1 1 15-5z" /></svg>
);
export const MenuIcon = ({ size = 20 }) => (
  <svg {...base} width={size} height={size} strokeWidth={2.2}><path d="M4 6h16M4 12h16M4 18h10" /></svg>
);
export const CloseIcon = ({ size = 16 }) => (
  <svg {...base} width={size} height={size} strokeWidth={2.2}><path d="M6 6l12 12M18 6L6 18" /></svg>
);
export const LinkIcon = ({ size = 16 }) => (
  <svg {...base} width={size} height={size}><path d="M14 4h6v6" /><path d="M20 4l-9 9" /><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></svg>
);

export function SuggestionGlyph({ icon }: { icon: SuggestionIcon }) {
  switch (icon) {
    case "score":
      return <svg {...base}><path d="M2 9l10-5 10 5-10 5z" /><path d="M6 11v5c3 3 9 3 12 0v-5" /></svg>;
    case "fee":
      return <svg {...base}><rect x="2" y="6" width="20" height="13" rx="3" /><circle cx="12" cy="12.5" r="3" /></svg>;
    case "cert":
      return <svg {...base}><rect x="4" y="3" width="16" height="13" rx="2" /><path d="M8 7h8M8 11h5" /><path d="M10 16l-1 5 3-2 3 2-1-5" /></svg>;
    case "rule":
      return <svg {...base}><path d="M4 20l4-1 11-11-3-3L5 16z" /><path d="M14 7l3 3" /></svg>;
  }
}
