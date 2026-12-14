/**
 * AdminShell - dark admin layout (232px #111 sidebar, #fafaf8 content). Collapses to a dark horizontal
 * tab bar on phones.
 * Props: section (string: "overview" | "listings" | "verifications" | "reports" | "users"),
 *        onSection (fn(sectionKey)), counts (optional object e.g. { listings: 207, verifications: 17, reports: 10 }
 *        shown as red pills), title (string, optional; defaults to the section label), actions (node, optional,
 *        right of title), children.
 */
import React from "react";
import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import Logo from "../bidca/Logo";

export const ADMIN_SECTIONS = [
  ["overview", "Overview"],
  ["listings", "Listings"],
  ["verifications", "Verifications"],
  ["reports", "Reports"],
  ["users", "Users"],
];

export default function AdminShell({ section = "overview", onSection, counts = {}, title, actions, children }) {
  const label = (ADMIN_SECTIONS.find(([k]) => k === section) || [])[1];
  const pill = (k) =>
    counts[k] ? <span className="rounded-full bg-red px-[7px] py-0.5 font-mono text-xs text-white">{counts[k]}</span> : null;

  return (
    <div className="flex min-h-screen flex-col bg-surface font-sans text-ink md:flex-row" data-testid="admin-shell">
      <aside className="flex flex-none flex-col gap-0.5 bg-ink px-3.5 py-4 text-[15px] text-[#e9e9e9] md:w-[232px] md:py-6">
        <div className="flex items-center gap-2.5 px-2.5 pb-3 md:pb-[22px]">
          <span className="flex rounded-lg bg-white px-2 py-1.5"><Logo height={24} to="/" /></span>
          <span className="text-xs uppercase tracking-[0.14em] text-[#9a9a9a]">Admin</span>
        </div>
        <nav aria-label="Admin sections" className="no-scrollbar flex gap-1 overflow-x-auto md:flex-col md:gap-0.5 md:overflow-visible">
          {ADMIN_SECTIONS.map(([key, text]) => {
            const on = key === section;
            return (
              <button
                key={key}
                type="button"
                onClick={() => onSection && onSection(key)}
                aria-current={on ? "page" : undefined}
                className={`flex flex-none items-center justify-between gap-3 whitespace-nowrap rounded-[10px] px-3 py-2.5 text-left ${on ? "bg-[#2a2a2a] font-semibold text-white" : "text-[#bdbdbd] hover:text-white"}`}
                data-testid={`admin-nav-${key}`}
              >
                <span>{text}</span>{pill(key)}
              </button>
            );
          })}
        </nav>
        <Link to="/" className="mt-3 flex items-center gap-2 px-3 py-2.5 text-sm text-[#9a9a9a] hover:text-white md:mt-auto">
          <ArrowLeft size={16} strokeWidth={1.75} />Back to site
        </Link>
      </aside>
      <main className="min-w-0 flex-1 px-5 pb-14 pt-8 md:px-11 md:pt-9">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <h1 className="m-0 font-display text-3xl font-extrabold tracking-[-0.03em] md:text-4xl">{title || label}</h1>
          {actions}
        </div>
        {children}
      </main>
    </div>
  );
}
