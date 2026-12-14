/**
 * useCountdown(endTime) - ticks every second.
 * Returns { ended, ms, urgent, text } as produced by timeLeft() in lib/format.js.
 */
import { useEffect, useState } from "react";
import { timeLeft } from "../lib/format";

export default function useCountdown(endTime) {
  const [state, setState] = useState(() => timeLeft(endTime));

  useEffect(() => {
    setState(timeLeft(endTime));
    const id = setInterval(() => {
      const next = timeLeft(endTime);
      setState(next);
      if (next.ended) clearInterval(id);
    }, 1000);
    return () => clearInterval(id);
  }, [endTime]);

  return state;
}

export { useCountdown };
