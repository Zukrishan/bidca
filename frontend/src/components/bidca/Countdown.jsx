/**
 * Countdown - live time left until an ISO end time.
 * Props: endTime (ISO string), className (extra classes), showLabel (bool, prefix "Ends in"),
 *        endedText (default "Ended"), tone ("auto" | "red" | "ink"; auto = red when < 1h left, otherwise ink),
 *        short (bool: "2d 23h" / "23h 55m" / "54m 12s" in place of "2d 23:55:13").
 * Mono tabular text. Red-text (#c4141b) when under 1 hour (or tone="red"), ink-3 when ended.
 */
import React from "react";
import useCountdown from "../../hooks/useCountdown";

export default function Countdown({ endTime, className = "", showLabel = false, endedText = "Ended", tone = "auto", short = false }) {
  const { ended, urgent, text, short: shortText } = useCountdown(endTime);
  const color = ended ? "text-ink-3" : tone === "red" || (tone === "auto" && urgent) ? "text-red-text" : "text-ink";
  return (
    <span className={`font-mono tabular-nums ${color} ${className}`} data-testid="countdown">
      {showLabel && !ended ? "Ends in " : ""}
      {ended ? endedText : short ? shortText : text}
    </span>
  );
}
