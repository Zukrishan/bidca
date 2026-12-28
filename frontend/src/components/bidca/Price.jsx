/**
 * Price - CAD amount in bold aligned figures. Whole dollars drop the cents.
 * Props: amount (number), size ("sm" | "md" | "lg" | "xl"; default "md"), muted (bool, lighter + grey),
 *        strike (bool), live (bool: a new amount rolls up once in red), className.
 */
import React from "react";
import { formatPrice } from "../../lib/format";

const SIZES = { sm: "text-[17px]", md: "text-[24px]", lg: "text-[30px]", xl: "text-[52px] sm:text-[64px] tracking-[-0.03em]" };

export default function Price({ amount, size = "md", muted = false, strike = false, live = false, className = "" }) {
  return (
    <span className={`inline-block overflow-hidden leading-[1.05] tabular-nums ${SIZES[size] || SIZES.md} ${muted ? "font-medium text-ink-3" : "font-bold"} ${strike ? "line-through" : ""} ${className}`}>
      <span key={amount} className={`inline-block ${live ? "price-roll" : ""}`}>{formatPrice(amount)}</span>
    </span>
  );
}
