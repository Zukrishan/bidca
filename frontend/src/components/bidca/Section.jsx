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
      <div className="mb-5 flex items-baseline justify-between gap-4 sm:mb-6">
        <h2 className="m-0 font-display text-2xl font-bold tracking-[-0.02em] text-ink sm:text-[28px]">{title}</h2>
        <div className="flex items-center gap-4">
          {actions}
          {to && (
            <Link to={to} className="text-[15px] font-medium text-ink hover:text-red">
              {linkLabel} <span aria-hidden="true">→</span>
            </Link>
          )}
        </div>
      </div>
      {children}
    </section>
  );
}
