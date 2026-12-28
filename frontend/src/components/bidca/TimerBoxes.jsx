/** TimerBoxes - days / hours / minutes / seconds left, in four boxes. Turns red in the last hour. Props: endTime (ISO). */
import React from "react";
import useCountdown from "../../hooks/useCountdown";

const pad = (n) => String(n).padStart(2, "0");

export default function TimerBoxes({ endTime }) {
  const { ms, urgent, ended, short } = useCountdown(endTime);
  if (!endTime) return null;
  const t = Math.floor(ms / 1000);
  const d = Math.floor(t / 86400);
  const boxes = [[d, d === 1 ? "day" : "days"], [pad(Math.floor((t % 86400) / 3600)), "hrs"], [pad(Math.floor((t % 3600) / 60)), "min"], [pad(t % 60), "sec"]];
  return (
    <div role="timer" aria-label={ended ? "Ended" : `${short} left`} data-testid="timer-boxes" className="grid grid-cols-4 gap-2">
      {boxes.map(([n, label]) => (
        <div key={label} aria-hidden="true" className={`rounded-md px-1 py-2.5 text-center ${urgent ? "bg-red text-white" : "bg-wash text-ink"}`}>
          <div className="text-[28px] font-bold leading-none tabular-nums sm:text-[32px]"><span key={n} className="tick-in inline-block">{n}</span></div>
          <div className={`mt-1.5 text-[13px] ${urgent ? "" : "text-ink-2"}`}>{label}</div>
        </div>
      ))}
    </div>
  );
}
