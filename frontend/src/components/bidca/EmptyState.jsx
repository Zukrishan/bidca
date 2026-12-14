/**
 * EmptyState - centred "nothing here" block.
 * Props: icon (lucide-react component, optional), title (string), description (string, optional),
 *        action (node, optional, e.g. a Link/button), className.
 */
import React from "react";

export default function EmptyState({ icon: Icon, title, description, action, className = "" }) {
  return (
    <div className={`flex flex-col items-center justify-center rounded-2xl border border-dashed border-line-strong px-6 py-14 text-center ${className}`}>
      {Icon && (
        <span className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-wash text-ink-2">
          <Icon size={22} strokeWidth={1.75} aria-hidden="true" />
        </span>
      )}
      <h3 className="font-display text-xl font-bold tracking-tight text-ink">{title}</h3>
      {description && <p className="mt-2 max-w-sm text-[15px] leading-relaxed text-ink-2">{description}</p>}
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}
