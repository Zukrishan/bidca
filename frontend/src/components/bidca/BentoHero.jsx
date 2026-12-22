/**
 * BentoHero - the home page's first screen: a grid of tiles built from live data.
 *
 * Desktop (lg+), 4 columns x 3 rows:
 *   [ headline + search (2x2) ][ lot A (tall) ][ lot B        ]
 *   [                         ][             ][ live count   ]
 *   [ latest bids    ][ lot C ][ lot D       ][ lot E        ]
 * Phone/tablet: headline tile, then the latest-bids and live-count tiles side by side,
 * then the lots as a row you swipe sideways.
 *
 * Props: lots (active listings sorted by ending soonest), total (how many are live),
 *        loading (bool), keywords (popular searches).
 * Empty lot slots are filled with category photo tiles, so the grid always looks complete.
 */
import React, { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, ArrowUpRight, Search } from "lucide-react";
import axios from "axios";
import TimerPill from "./TimerPill";
import { API, formatCAD } from "../../App";
import { formatRelative } from "../../lib/format";
import { CATEGORY_PHOTOS } from "../../lib/photos";

const tile = "bento-tile relative overflow-hidden rounded-[24px]";
const delay = (i) => ({ animationDelay: `${i * 70}ms` });

// Where each of the five photo tiles sits on desktop (lot A is the tall one).
const LOT_SLOTS = [
  "lg:col-start-3 lg:row-start-1 lg:row-span-2",
  "lg:col-start-4 lg:row-start-1",
  "lg:col-start-2 lg:row-start-3",
  "lg:col-start-3 lg:row-start-3",
  "lg:col-start-4 lg:row-start-3",
];
export const HERO_LOTS = LOT_SLOTS.length;
const FILL_CATEGORIES = ["Vehicles", "Musical Instruments", "Home & Garden", "Sports & Outdoors", "Collectibles & Art"];

function LotTile({ lot, slot, index }) {
  const fixed = lot.listing_type === "fixed_price";
  const price = fixed ? lot.buy_it_now_price || lot.starting_bid : lot.current_bid || lot.starting_bid;
  const bids = lot.bid_count || 0;
  return (
    <Link
      to={`/auctions/${lot._id || lot.id}`}
      className={`${tile} ${slot} group block shrink-0 snap-start bg-wash text-white hover:text-white max-lg:aspect-[4/5] max-lg:w-[68%] sm:max-lg:w-[40%]`}
      style={delay(index + 2)}
      data-testid="bento-lot"
    >
      {lot.images?.[0] && (
        <img src={lot.images[0]} alt="" className="absolute inset-0 h-full w-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.05]" />
      )}
      <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/45 to-black/0" />
      {fixed ? (
        <span className="absolute left-3 top-3 rounded-full bg-white px-2.5 py-1 text-xs font-semibold text-ink">Buy it now</span>
      ) : (
        <TimerPill endTime={lot.end_time} className="absolute left-3 top-3" />
      )}
      <div className="absolute inset-x-0 bottom-0 p-4">
        <div className="line-clamp-2 text-[15px] font-semibold leading-snug">{lot.title}</div>
        <div className="mt-2 flex items-end justify-between gap-3">
          <div>
            <div className="text-[11px] uppercase tracking-[0.08em] text-white/75">{fixed ? "Buy it now" : bids > 0 ? "Current bid" : "Starting bid"}</div>
            <span className="font-mono text-lg font-semibold tabular-nums">{formatCAD(price || 0)}</span>
          </div>
          {!fixed && <span className="text-[13px] text-white/85">{bids} {bids === 1 ? "bid" : "bids"}</span>}
        </div>
      </div>
    </Link>
  );
}

function CategoryTile({ name, slot, index }) {
  return (
    <Link
      to={`/auctions?category=${encodeURIComponent(name)}`}
      className={`${tile} ${slot} group block shrink-0 snap-start bg-wash text-white hover:text-white max-lg:aspect-[4/5] max-lg:w-[68%] sm:max-lg:w-[40%]`}
      style={delay(index + 2)}
    >
      <img src={CATEGORY_PHOTOS[name]} alt="" className="absolute inset-0 h-full w-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.05]" />
      <div className="absolute inset-0 bg-gradient-to-t from-black/75 via-black/10 to-transparent" />
      <div className="absolute inset-x-0 bottom-0 flex items-end justify-between gap-2 p-4">
        <div>
          <div className="text-xs text-white/80">Browse</div>
          <div className="text-[15px] font-semibold">{name}</div>
        </div>
        <ArrowUpRight className="h-5 w-5" aria-hidden="true" />
      </div>
    </Link>
  );
}

function SkeletonTile({ slot }) {
  return <div className={`${tile} ${slot} shrink-0 animate-pulse bg-wash max-lg:aspect-[4/5] max-lg:w-[68%] sm:max-lg:w-[40%]`} />;
}

function HeadlineTile({ keywords }) {
  const [q, setQ] = useState("");
  const navigate = useNavigate();
  const submit = (e) => {
    e.preventDefault();
    const term = q.trim();
    navigate(term ? `/auctions?q=${encodeURIComponent(term)}` : "/auctions");
  };
  return (
    <div className={`${tile} flex flex-col justify-between gap-8 bg-ink p-7 text-white sm:p-10 lg:col-span-2 lg:col-start-1 lg:row-span-2 lg:row-start-1`} style={delay(0)}>
      <p className="m-0 text-[13px] font-semibold uppercase tracking-[0.14em] text-white/70">BC's peer-to-peer bidding &amp; auction platform</p>
      <div>
        <h1 className="m-0 font-display text-[44px] font-extrabold leading-[0.95] tracking-[-0.035em] sm:text-[64px] xl:text-[72px]">
          Bid local.<br />Win something <span className="text-[#ff4b53]">good.</span>
        </h1>
        <p className="mb-0 mt-5 max-w-[460px] text-base leading-[1.55] text-white/75 sm:text-[17px]">
          Real things from real people across BC. Set your max once and we bid for you.
        </p>
      </div>
      <div>
        <form onSubmit={submit} role="search" className="flex items-center gap-2 rounded-full bg-white p-1.5 pl-5">
          <Search className="h-5 w-5 shrink-0 text-ink-3" aria-hidden="true" />
          <label htmlFor="hero-search" className="sr-only">Search auctions</label>
          <input
            id="hero-search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search cameras, bikes, guitars…"
            className="min-w-0 flex-1 bg-transparent py-2.5 text-base text-ink outline-none placeholder:text-ink-3"
            data-testid="hero-search"
          />
          <button type="submit" className="rounded-full bg-red px-5 py-3 text-[15px] font-semibold text-white hover:bg-red-text sm:px-7">Search</button>
        </form>
        {keywords.length > 0 && (
          <div className="mt-4 flex flex-wrap items-center gap-2 text-sm">
            {keywords.slice(0, 5).map((k) => (
              <Link key={k} to={`/auctions?q=${encodeURIComponent(k)}`} className="rounded-full bg-white/10 px-3.5 py-1.5 text-white hover:bg-white/20 hover:text-white">{k}</Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function LiveTile({ total, loading }) {
  return (
    <Link to="/auctions" className={`${tile} group flex flex-col justify-between gap-4 bg-red p-5 text-white hover:text-white sm:p-6 lg:col-start-4 lg:row-start-2`} style={delay(1)} data-testid="bento-live">
      <div className="flex items-center gap-2 text-[13px] font-semibold uppercase tracking-[0.12em]">
        <span className="live-badge h-2 w-2 rounded-full bg-white" />Live now
      </div>
      <div>
        <div className="font-mono text-[52px] font-semibold leading-none tabular-nums sm:text-[64px]">{loading ? "–" : total}</div>
        <div className="mt-2 flex items-end justify-between gap-2 text-[15px] leading-snug">
          <span>{total === 1 ? "auction" : "auctions"} live across BC</span>
          <ArrowRight className="h-5 w-5 shrink-0 transition-transform group-hover:translate-x-1" aria-hidden="true" />
        </div>
      </div>
    </Link>
  );
}

const FEED_POLL_MS = 20000;
const FEED_STEP_MS = 3500;
const reducedMotion = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** Latest bids on live lots, one at a time, sliding in. Who bid is never shown. */
function BidFeedTile() {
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
        // A bid we haven't seen yet goes straight to the front of the rotation.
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

  const box = `${tile} flex flex-col justify-between gap-3 border border-line bg-white p-5 text-ink hover:text-ink sm:p-6 lg:col-start-1 lg:row-start-3`;
  if (!bids.length) {
    return (
      <Link to="/how-it-works" className={box} style={delay(1)}>
        <div className="text-[13px] font-semibold uppercase tracking-[0.12em] text-ink-3">Proxy bidding</div>
        <div className="font-display text-[22px] font-bold leading-tight">Set your max.<br />We bid for you.</div>
      </Link>
    );
  }
  const b = bids[i % bids.length];
  return (
    <Link to={`/auctions/${b.listing_id}`} className={box} style={delay(1)} data-testid="bid-feed" aria-live="polite">
      <div className="flex items-center gap-2 text-[13px] font-semibold uppercase tracking-[0.12em] text-ink-3">
        <span className="live-badge h-2 w-2 rounded-full bg-red" aria-hidden="true" />Latest bids
      </div>
      <div key={b.id} className="feed-in flex min-w-0 items-center gap-3" data-testid="bid-feed-item">
        {b.image && <img src={b.image} alt="" className="hidden h-12 w-12 shrink-0 rounded-xl object-cover sm:block" />}
        <div className="min-w-0">
          <div className="font-mono text-[26px] font-semibold leading-none tabular-nums text-red-text">{formatCAD(b.amount)}</div>
          <div className="mt-1.5 line-clamp-1 text-sm font-medium text-ink-2">on {b.title}</div>
          <div className="text-xs text-ink-3">{[b.city, formatRelative(b.created_at)].filter(Boolean).join(" · ")}</div>
        </div>
      </div>
    </Link>
  );
}

export default function BentoHero({ lots = [], total = 0, loading = false, keywords = [] }) {
  // Photo tiles: the lots ending soonest, then categories for any empty slot.
  const pool = lots.slice(0, LOT_SLOTS.length);
  const fills = FILL_CATEGORIES.filter((c) => CATEGORY_PHOTOS[c]);

  return (
    <section className="mx-auto max-w-[1280px] px-4 pb-10 pt-5 sm:px-8 sm:pb-14 sm:pt-8" data-testid="bento-hero">
      <div className="flex flex-col gap-3 lg:grid lg:grid-cols-4 lg:grid-rows-[minmax(220px,1fr)_minmax(220px,1fr)_minmax(176px,auto)] lg:gap-3.5">
        <HeadlineTile keywords={keywords} />
        <div className="grid grid-cols-2 gap-3 lg:contents">
          <BidFeedTile />
          <LiveTile total={total} loading={loading} />
        </div>
        <div className="no-scrollbar -mx-4 flex snap-x snap-mandatory gap-3 overflow-x-auto px-4 sm:-mx-8 sm:px-8 lg:contents">
          {LOT_SLOTS.map((slot, i) => {
            if (loading) return <SkeletonTile key={i} slot={slot} />;
            if (pool[i]) return <LotTile key={pool[i]._id || pool[i].id} lot={pool[i]} slot={slot} index={i} />;
            const cat = fills[i - pool.length];
            return cat ? <CategoryTile key={cat} name={cat} slot={slot} index={i} /> : null;
          })}
        </div>
      </div>
    </section>
  );
}
