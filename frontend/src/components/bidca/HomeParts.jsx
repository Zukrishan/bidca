/**
 * HomeParts - small pieces used by pages/Home.jsx.
 * GridSkeleton for loading states, InlineError with a retry button.
 */
import React from "react";

export function GridSkeleton({ count = 4, compact = false }) {
  return (
    <div className={compact ? "grid gap-x-6 gap-y-8 md:grid-cols-2 xl:grid-cols-3" : "grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-3 min-[1500px]:grid-cols-4 min-[1900px]:grid-cols-5"} aria-hidden="true">
      {Array.from({ length: count }).map((_, i) =>
        compact ? (
          <div key={i} className="flex items-center gap-[18px]">
            <div className="h-[132px] w-[132px] shrink-0 animate-pulse rounded-xl bg-wash" />
            <div className="flex-1 space-y-3"><div className="h-3 w-1/3 animate-pulse rounded bg-wash" /><div className="h-4 w-full animate-pulse rounded bg-wash" /><div className="h-4 w-1/2 animate-pulse rounded bg-wash" /></div>
          </div>
        ) : (
          <div key={i}>
            <div className="aspect-[4/3] animate-pulse rounded-lg bg-wash" />
            <div className="mt-3.5 h-4 w-4/5 animate-pulse rounded bg-wash" />
            <div className="mt-2 h-4 w-1/2 animate-pulse rounded bg-wash" />
          </div>
        )
      )}
    </div>
  );
}

export function InlineError({ message = "Could not load this section.", onRetry }) {
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-card px-4 py-3 text-sm text-ink-2" role="alert">
      <span>{message}</span>
      {onRetry && <button type="button" onClick={onRetry} className="rounded-md border border-line-strong px-4 py-1.5 font-semibold text-ink hover:bg-wash">Try again</button>}
    </div>
  );
}
