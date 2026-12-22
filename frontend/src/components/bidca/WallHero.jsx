/**
 * WallHero - the home page's first screen, lots first: a short centred headline and one search,
 * then a wide band of real lot photos drifting sideways (hover pauses it, click opens the lot),
 * then one quiet line with the latest bid and a link to everything live.
 * Props: lots (live listings), total (live count), loading (bool), keywords (popular searches).
 * Reduced motion: the band stands still and scrolls by hand (.wall-band / .wall-track in index.css).
 */
import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Search } from "lucide-react";
import TimerPill from "./TimerPill";
import BidFeed from "./BidFeed";
import { formatCAD } from "../../App";

const priceOf = (l) => (l.listing_type === "fixed_price" ? l.buy_it_now_price || l.starting_bid : l.current_bid || l.starting_bid) || 0;
const labelOf = (l) => (l.listing_type === "fixed_price" ? "Buy it now" : (l.bid_count || 0) > 0 ? "Current bid" : "Starting bid");
const idOf = (l) => l._id || l.id;

function SearchBar({ className = "", center = false }) {
  const [q, setQ] = useState("");
  const navigate = useNavigate();
  const submit = (e) => {
    e.preventDefault();
    const term = q.trim();
    navigate(term ? `/auctions?q=${encodeURIComponent(term)}` : "/auctions");
  };
  return (
    <form onSubmit={submit} role="search" className={`flex items-center gap-2 rounded-full border border-line-strong bg-white p-1.5 pl-5 shadow-[0_6px_24px_-12px_rgba(0,0,0,0.25)] ${center ? "mx-auto" : ""} ${className}`}>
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
  );
}

function Chips({ keywords, center = false }) {
  if (!keywords.length) return null;
  return (
    <div className={`mt-4 flex flex-wrap items-center gap-2 text-sm ${center ? "justify-center" : ""}`}>
      <span className="mr-1 text-ink-3">Popular</span>
      {keywords.slice(0, 5).map((k) => (
        <Link key={k} to={`/auctions?q=${encodeURIComponent(k)}`} className="rounded-full bg-wash px-3.5 py-1.5 text-ink hover:text-red">{k}</Link>
      ))}
    </div>
  );
}

function Headline({ className = "" }) {
  return (
    <h1 className={`m-0 font-display font-extrabold leading-[0.98] tracking-[-0.035em] text-ink ${className}`}>
      Bid local. <span className="sm:whitespace-nowrap">Win something <span className="text-red">good.</span></span>
    </h1>
  );
}

function WallCard({ lot }) {
  const fixed = lot.listing_type === "fixed_price";
  return (
    <Link to={`/auctions/${idOf(lot)}`} className="group block w-[220px] shrink-0 text-ink hover:text-ink sm:w-[250px]" data-testid="wall-card">
      <div className="relative aspect-[4/5] overflow-hidden rounded-[22px] bg-wash">
        {lot.images?.[0] && <img src={lot.images[0]} alt="" className="h-full w-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.05]" />}
        {fixed
          ? <span className="absolute left-3 top-3 rounded-full bg-white/95 px-2.5 py-1 text-xs font-semibold">Buy it now</span>
          : <TimerPill endTime={lot.end_time} className="absolute left-3 top-3" />}
      </div>
      <div className="mt-3 line-clamp-1 px-1 text-[15px] font-semibold">{lot.title}</div>
      <div className="mt-0.5 flex items-baseline gap-2 px-1">
        <span className="font-mono text-[17px] font-semibold tabular-nums">{formatCAD(priceOf(lot))}</span>
        <span className="text-xs text-ink-3">{labelOf(lot)}</span>
      </div>
    </Link>
  );
}

export default function WallHero({ lots = [], total = 0, loading = false, keywords = [] }) {
  // Repeat the lots so the band is always wider than the screen, then twice more for a seamless loop.
  const base = lots.length ? Array.from({ length: Math.max(1, Math.ceil(10 / lots.length)) }, () => lots).flat() : [];
  const band = [...base, ...base];
  return (
    <section className="pb-14 pt-12 sm:pb-16 sm:pt-16" data-testid="wall-hero">
      <div className="hero-rise mx-auto max-w-[900px] px-5 text-center sm:px-8">
        <p className="m-0 text-[13px] font-semibold uppercase tracking-[0.14em] text-red-text">BC's peer-to-peer bidding &amp; auction platform</p>
        <Headline className="mt-4 text-[44px] sm:text-[64px] xl:text-[72px]" />
        <p className="mx-auto mb-0 mt-5 max-w-[560px] text-[17px] leading-[1.55] text-ink-2 sm:text-[19px]">
          Real things from real people across BC. Set your max once and BidCa bids for you.
        </p>
        <SearchBar center className="mt-8 max-w-[560px]" />
        <Chips keywords={keywords} center />
      </div>

      <div className="wall-band relative mt-12 sm:mt-14" data-testid="wall-band">
        {loading ? (
          <div className="flex gap-5 overflow-hidden px-5">
            {Array.from({ length: 6 }).map((_, i) => <div key={i} className="aspect-[4/5] w-[220px] shrink-0 animate-pulse rounded-[22px] bg-wash sm:w-[250px]" />)}
          </div>
        ) : (
          <div className="wall-track flex w-max gap-5 px-2.5" style={{ "--wall-duration": `${Math.max(30, base.length * 6)}s` }}>
            {band.map((l, i) => <WallCard key={`${idOf(l)}-${i}`} lot={l} />)}
          </div>
        )}
      </div>

      <div className="mx-auto mt-10 flex max-w-[1280px] flex-wrap items-center justify-center gap-x-8 gap-y-3 px-5 sm:px-8">
        <BidFeed />
        {!loading && total > 0 && (
          <Link to="/auctions" className="group inline-flex items-center gap-2 text-[15px] font-semibold text-ink hover:text-ink" data-testid="hero-live-link">
            See all {total} live {total === 1 ? "lot" : "lots"}
            <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" aria-hidden="true" />
          </Link>
        )}
      </div>
    </section>
  );
}
