/**
 * Price - mono, tabular CAD amount.
 * Props: amount (number), size ("sm" | "md" | "lg" | "xl"; default "md" = 18px semibold),
 *        muted (bool, regular weight + grey), strike (bool), className.
 */
import React from "react";
import { formatCAD } from "../../App";

const SIZES = { sm: "text-sm", md: "text-lg", lg: "text-2xl", xl: "text-3xl" };

export default function Price({ amount, size = "md", muted = false, strike = false, className = "" }) {
  return (
    <span
      className={`font-mono tabular-nums ${SIZES[size] || SIZES.md} ${muted ? "font-medium text-ink-3" : "font-semibold text-ink"} ${strike ? "line-through" : ""} ${className}`}
    >
      {formatCAD(amount)}
    </span>
  );
}
