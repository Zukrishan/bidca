/**
 * TimerPill - countdown chip that sits on a lot photo.
 * More than a day left: calm and still ("Ends in 2d 22h"). Under a day: pulsing dot and ticking
 * seconds that slide in ("Ends in 22h 58m 21s"). Under an hour: solid red.
 * Props: endTime (ISO string), className (position classes, e.g. "absolute left-3 top-3").
 * Motion stops when the visitor prefers reduced motion (see .tick-in and .live-badge in index.css).
 */
import React from "react";
import useCountdown from "../../hooks/useCountdown";

const pad = (n) => String(n).padStart(2, "0");
const DAY = 86400;

function parts(ms) {
  const t = Math.floor(ms / 1000);
  return { t, d: Math.floor(t / DAY), h: Math.floor((t % DAY) / 3600), m: Math.floor((t % 3600) / 60), s: t % 60 };
}

function Ticking({ ms }) {
  const { d, h, m, s } = parts(ms);
  const lead = d > 0 ? `${d}d ${h}h ${pad(m)}m` : h > 0 ? `${h}h ${pad(m)}m` : `${m}m`;
  return (
    <span className="font-mono tabular-nums">
      {lead}{" "}
      <span key={s} className="tick-in inline-block">{pad(s)}s</span>
    </span>
  );
}

export default function TimerPill({ endTime, className = "" }) {
  const { ended, ms, urgent } = useCountdown(endTime);
  if (!endTime) return null;
  if (ended) {
    return <span className={`inline-flex items-center rounded-full bg-white/95 px-2.5 py-1 text-xs font-semibold text-ink-3 ${className}`}>Ended</span>;
  }
  const calm = ms > DAY * 1000;
  const { d, h } = parts(ms);
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold shadow-sm backdrop-blur ${urgent ? "bg-red text-white" : "bg-white/95 text-ink"} ${className}`}
      data-testid="timer-pill"
      data-calm={calm ? "true" : "false"}
    >
      <span className={`${calm ? "" : "live-badge"} h-1.5 w-1.5 shrink-0 rounded-full ${urgent ? "bg-white" : calm ? "bg-ink-3" : "bg-red"}`} aria-hidden="true" />
      <span className="max-sm:sr-only font-sans font-medium opacity-75">Ends in</span>
      {calm ? <span className="font-mono tabular-nums">{d}d {h}h</span> : <Ticking ms={ms} />}
    </span>
  );
}
