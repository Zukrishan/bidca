/**
 * PageHeader - page title block (eyebrow/subtitle + H1 + right-aligned actions).
 * Props: title (string), subtitle (string/node, shown above the title like "Good afternoon, Sarah"),
 *        actions (node, right side), className.
 */
import React from "react";

export default function PageHeader({ title, subtitle, actions, className = "" }) {
  return (
    <div className={`flex flex-wrap items-end justify-between gap-4 ${className}`}>
      <div className="min-w-0">
        {subtitle && <p className="m-0 text-[15px] text-ink-3">{subtitle}</p>}
        <h1 className="mt-1.5 font-display text-3xl font-extrabold tracking-[-0.03em] text-ink sm:text-[40px] sm:leading-[1.1]">{title}</h1>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-3">{actions}</div>}
    </div>
  );
}
