/**
 * StatusPill - small rounded status label with a dot.
 * Props: status (string key, case-insensitive; one of winning, outbid, active, live, draft, pending, in_review,
 *        sold, unsold, ended, verified, rejected, countered, accepted, declined, cancelled; unknown keys render neutral
 *        with the key as label), label (optional override text), className.
 */
import React from "react";

const TONES = {
  green: "bg-ok-bg text-ok-fg",
  red: "bg-bad-bg text-bad-fg",
  amber: "bg-warn-bg text-warn-fg",
  grey: "bg-wash text-ink",
  dim: "bg-wash text-ink-3",
};

const MAP = {
  winning: ["Winning", "green"],
  outbid: ["Outbid", "red"],
  active: ["Live", "green"],
  live: ["Live", "green"],
  pending: ["In review", "amber"],
  in_review: ["In review", "amber"],
  pending_review: ["In review", "amber"],
  sold: ["Sold", "grey"],
  unsold: ["Unsold", "red"],
  ended: ["Ended", "dim"],
  verified: ["Verified", "green"],
  rejected: ["Rejected", "red"],
  countered: ["Countered", "amber"],
  accepted: ["Accepted", "green"],
  declined: ["Declined", "red"],
  cancelled: ["Cancelled", "dim"],
  draft: ["Draft", "dim"],
};

export default function StatusPill({ status, label, className = "" }) {
  const key = String(status || "").toLowerCase().replace(/[\s-]+/g, "_");
  const [text, tone] = MAP[key] || [String(status || "").replace(/_/g, " "), "dim"];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[13px] font-semibold leading-none ${TONES[tone]} ${className}`}
      data-testid="status-pill"
    >
      <span className="h-[7px] w-[7px] rounded-full bg-current" aria-hidden="true" />
      {label || text}
    </span>
  );
}
