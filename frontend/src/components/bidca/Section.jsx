/**
 * Section - section title row (H2 left, "See all" link right) followed by children.
 * Props: title (string), to (string, optional "See all" href), linkLabel (default "See all"),
 *        actions (node, optional extra right content), className, children.
 */
import React from "react";
import { Link } from "react-router-dom";

export default function Section({ title, to, linkLabel = "See all", actions, className = "", children }) {
  return (
    <section className={className}>
      <div className="mb-6 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
        <h2 className="m-0 type-section text-ink">{title}</h2>
        <div className="flex items-center gap-4">
          {actions}
          {to && (
            <Link to={to} className="shrink-0 text-[16px] font-semibold text-ink underline decoration-1 underline-offset-4 hover:text-ink hover:decoration-2">
              {linkLabel}
            </Link>
          )}
        </div>
      </div>
      {children}
    </section>
  );
}
