/**
 * TimerPill - a live countdown chip that sits on a lot photo, so time running out is felt, not just read.
 * Pulsing dot + "Ends in 2d 23h 14m 08s"; the seconds slide in as they tick. Red in the last hour.
 * Props: endTime (ISO string), className (position classes, e.g. "absolute left-3 bottom-3").
 * Motion stops when the visitor prefers reduced motion (see .tick-in and .live-badge in index.css).
 */
import React from "react";
import useCountdown from "../../hooks/useCountdown";

const pad = (n) => String(n).padStart(2, "0");

export default function TimerPill({ endTime, className = "" }) {
  const { ended, ms, urgent } = useCountdown(endTime);
  if (!endTime) return null;
  if (ended) {
    return <span className={`inline-flex items-center rounded-full bg-white/95 px-2.5 py-1 text-xs font-semibold text-ink-3 ${className}`}>Ended</span>;
  }
  const t = Math.floor(ms / 1000);
  const d = Math.floor(t / 86400), h = Math.floor((t % 86400) / 3600), m = Math.floor((t % 3600) / 60), s = t % 60;
  const lead = d > 0 ? `${d}d ${h}h ${pad(m)}m` : h > 0 ? `${h}h ${pad(m)}m` : `${m}m`;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold shadow-sm backdrop-blur ${urgent ? "bg-red text-white" : "bg-white/95 text-ink"} ${className}`}
      data-testid="timer-pill"
    >
      <span className={`live-badge h-1.5 w-1.5 shrink-0 rounded-full ${urgent ? "bg-white" : "bg-red"}`} aria-hidden="true" />
      <span className="max-sm:sr-only font-sans font-medium opacity-75">Ends in</span>
      <span className="font-mono tabular-nums">
        {lead}{" "}
        <span key={s} className="tick-in inline-block">{pad(s)}s</span>
      </span>
    </span>
  );
}
