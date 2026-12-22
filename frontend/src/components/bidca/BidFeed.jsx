/**
 * BidFeed - one quiet line with the latest bids on live lots, rotating every 3.5s:
 * "● Latest bid $190.00 on Laptop… · Vancouver · 30m ago". Polls every 20s; a bid not seen
 * before jumps to the front. Who bid is never shown (bid history stays private).
 * Renders nothing when there are no bids. Stops rotating when reduced motion is preferred.
 * Data: GET /api/listings/recent-bids.
 */
import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { API, formatCAD } from "../../App";
import { formatRelative } from "../../lib/format";

const FEED_POLL_MS = 20000;
const FEED_STEP_MS = 3500;
const reducedMotion = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** Latest bids on live lots, rotating one at a time; a bid not seen before jumps to the front. Who bid is never shown. */
function useBidFeed() {
  const [bids, setBids] = useState([]);
  const [i, setI] = useState(0);
  const [still, setStill] = useState(reducedMotion);
  const newest = useRef(null);

  useEffect(() => {
    let alive = true;
    const load = () => axios.get(`${API}/listings/recent-bids?limit=10`)
      .then((r) => {
        if (!alive) return;
        const next = r.data?.bids || [];
        if (next.length && newest.current && next[0].id !== newest.current) setI(0);
        newest.current = next[0]?.id || null;
        setBids(next);
      })
      .catch(() => {});
    load();
    const poll = setInterval(load, FEED_POLL_MS);
    return () => { alive = false; clearInterval(poll); };
  }, []);

  useEffect(() => {
    const mq = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    if (!mq) return undefined;
    const on = () => setStill(mq.matches);
    mq.addEventListener?.("change", on);
    return () => mq.removeEventListener?.("change", on);
  }, []);

  useEffect(() => {
    if (still || bids.length < 2) return undefined;
    const step = setInterval(() => setI((n) => (n + 1) % bids.length), FEED_STEP_MS);
    return () => clearInterval(step);
  }, [still, bids.length]);

  return bids.length ? bids[i % bids.length] : null;
}

export default function BidFeed() {
  const b = useBidFeed();
  if (!b) return null;
  return (
    <Link to={`/auctions/${b.listing_id}`} className="inline-flex min-w-0 max-w-full items-center gap-2 overflow-hidden text-[15px] text-ink-2 hover:text-ink" data-testid="bid-feed" aria-live="polite">
      <span className="live-badge h-2 w-2 shrink-0 rounded-full bg-red" aria-hidden="true" />
      <span className="shrink-0 font-semibold text-ink">Latest bid</span>
      <span key={b.id} className="feed-in min-w-0 truncate" data-testid="bid-feed-item">
        <span className="font-mono font-semibold text-red-text">{formatCAD(b.amount)}</span> on {b.title}
        <span className="text-ink-3">{" · "}{[b.city, formatRelative(b.created_at)].filter(Boolean).join(" · ")}</span>
      </span>
    </Link>
  );
}
