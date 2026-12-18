/**
 * Countdown - live time left until an ISO end time.
 * Props: endTime (ISO string), className (extra classes), showLabel (bool, prefix "Ends in"),
 *        endedText (default "Ended"), tone ("auto" | "red" | "ink"; auto = red when < 1h left, otherwise ink).
 * Mono tabular text. Red-text (#c4141b) when under 1 hour (or tone="red"), ink-3 when ended.
 */
import React from "react";
import useCountdown from "../../hooks/useCountdown";

export default function Countdown({ endTime, className = "", showLabel = false, endedText = "Ended", tone = "auto" }) {
  const { ended, urgent, text } = useCountdown(endTime);
  const color = ended ? "text-ink-3" : tone === "red" || (tone === "auto" && urgent) ? "text-red-text" : "text-ink";
  return (
    <span className={`font-mono tabular-nums ${color} ${className}`} data-testid="countdown">
      {showLabel && !ended ? "Ends in " : ""}
      {ended ? endedText : text}
    </span>
  );
}
