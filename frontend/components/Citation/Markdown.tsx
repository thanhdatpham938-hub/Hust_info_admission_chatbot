// Hiện câu trả lời markdown của backend (PLAN - Frontend 5.3; Q3: giữ khối Nguồn, [n] thành link; Q4: bảng cuộn ngang).
import type { ReactNode } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkBreaks from "remark-breaks";
import remarkGfm from "remark-gfm";
import type { Citation } from "@/lib/types";

/** URL http/https đọc được, null nếu không. Chuỗi chỉ trông giống link ("https://", "http://[x") làm `new URL`
 *  ném lỗi lúc render → trắng cả trang (code-review 2026-11-28): coi như chữ thường. */
function webUrl(href?: string): URL | null {
  if (!href) return null;
  try {
    const u = new URL(href);
    return u.protocol === "http:" || u.protocol === "https:" ? u : null;
  } catch {
    return null;
  }
}
const CITE = /^\[\d+\]$/;

/** [n] có trong citations → link markdown tới nguồn. [n] đã là link "[n](...)" thì bỏ qua. */
function linkCitations(text: string, citations: Citation[]): string {
  const byN = new Map(citations.filter((c) => c.n != null && webUrl(c.url)).map((c) => [c.n, c]));
  return text.replace(/\[(\d+)\](?!\()/g, (whole, n: string) => {
    const c = byN.get(Number(n));
    if (!c) return whole;
    const title = (c.location ? `${c.title} — ${c.location}` : c.title).replace(/"/g, "'");
    return `[\\[${n}\\]](<${c.url}> "${title}")`;
  });
}

const text = (children: ReactNode) => (typeof children === "string" ? children : Array.isArray(children) ? children.join("") : "");

const components: Components = {
  a({ href, title, children }) {
    const u = webUrl(href);
    if (!u) return <span>{children}</span>; // chặn javascript:, mailto lạ, link sai dạng
    const label = text(children);
    const cite = CITE.test(label);
    // URL trần (khối Nguồn của backend): chỉ hiện tên miền, URL đầy đủ ở title khi rê chuột
    const bare = label === href;
    const shown = bare ? `${u.hostname}${u.pathname.length > 1 ? "/…" : ""}` : children;
    return (
      <a
        href={href}
        title={title ?? (bare ? href : undefined)}
        target="_blank"
        rel="noopener noreferrer"
        className={cite ? "mx-px align-super text-[11px] font-bold no-underline" : "break-words underline"}
      >
        {shown}
      </a>
    );
  },
  table: ({ children }) => (
    <div className="my-1 overflow-x-auto rounded-xl border border-edge bg-white shadow-chip">
      <table className="w-full border-collapse text-sm">{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th className="whitespace-nowrap border-b border-edge bg-tint px-3 py-2 text-left font-semibold text-brand-dark">{children}</th>
  ),
  td: ({ children }) => <td className="border-b border-line px-3 py-2 align-top last:border-b-0">{children}</td>,
  p: ({ children }) => <p className="my-0">{children}</p>,
  ul: ({ children }) => <ul className="my-0 list-disc space-y-1 pl-5">{children}</ul>,
  ol: ({ children }) => <ol className="my-0 list-decimal space-y-1 pl-5">{children}</ol>,
  strong: ({ children }) => <strong className="font-bold">{children}</strong>,
};

export function Markdown({ text: md, citations }: { text: string; citations: Citation[] }) {
  return (
    <div className="flex min-w-0 flex-col gap-2.5 break-words">
      <ReactMarkdown remarkPlugins={[remarkGfm, remarkBreaks]} components={components}>
        {linkCitations(md, citations)}
      </ReactMarkdown>
    </div>
  );
}
