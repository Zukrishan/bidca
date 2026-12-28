/**
 * LiveStage - "Ending soon" on the home page: one live lot "on stage" with its price, countdown, latest bids and bid button,
 * and the next lots in a strip underneath. On large screens the next lot comes on every few seconds; pointing at or
 * tabbing into the stage holds it, and the pause button or choosing a lot stops it. Nothing moves with reduced motion.
 * From 1700px wide the strip becomes a column on the right, so the photo keeps its shape.
 * With nothing live the stage shows False Creek and invites the visitor to sell.
 * With `first` it is the first screen of the "On stage" landing style: page heading, less space around it.
 * Props: lots (up to 5, soonest to close first, prices already live), total (live lot count), loading.
 */
import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { BadgeCheck, Pause, Play } from "lucide-react";
import { API } from "../../App";
import Price from "./Price";
import TimerBoxes from "./TimerBoxes";
import { LotPhoto, LotStatus } from "./LotCard";
import { formatPrice, formatRelative, lotFacts } from "../../lib/format";
import { HERO_PHOTO } from "../../lib/photos";

const STAGE = "grid overflow-hidden rounded-2xl bg-card lg:h-[min(var(--stage-max,580px),calc(100vh-342px))] lg:min-h-[464px] lg:grid-cols-[minmax(0,1fr)_minmax(400px,32%)] lg:grid-rows-[minmax(0,1fr)] min-[1700px]:h-[clamp(560px,calc(100vh-var(--stage-off,255px)),860px)] min-[1700px]:grid-cols-[minmax(0,1fr)_430px]";
const PHOTO = "h-[64vw] max-h-[420px] lg:h-full lg:max-h-none";
const BTN = "flex min-h-[52px] items-center justify-center rounded-md px-5 text-center text-[17px] font-bold";

/**
 * Fills the space between the countdown and the buttons with the lot's latest bids and its seller.
 * Lines that do not fit wrap into a second, hidden column, so a short screen never shows half a line.
 */
function StageActivity({ lot, facts }) {
  const [bids, setBids] = useState([]);
  useEffect(() => {
    if (!facts.bids || facts.fixed) return undefined;
    let alive = true;
    axios.get(`${API}/listings/${facts.id}/bids?limit=3`).then((r) => { if (alive) setBids(r.data.bids || []); }).catch(() => {});
    return () => { alive = false; };
  }, [facts.id, facts.bids, facts.fixed]);
  const row = "flex w-full items-baseline justify-between gap-3 py-[5px] text-[15px]";
  return (
    <div className="hidden min-h-0 flex-1 flex-col flex-wrap overflow-hidden lg:flex" data-testid="stage-activity">
      <div className="h-0 w-full" />
      {bids.map((b, i) => (
        <div key={`${b.created_at}${b.amount}`} className={`feed-in ${row} ${i ? "text-ink-2" : ""}`}>
          <span className="min-w-0 truncate"><span className={i ? "" : "font-semibold"}>{b.bidder_name}</span> {i ? "bid" : "is leading at"} <span className="font-semibold tabular-nums">{formatPrice(b.amount)}</span></span>
          <span className="shrink-0 text-[14px] text-ink-3">{formatRelative(b.created_at)}</span>
        </div>
      ))}
      {!facts.fixed && !facts.bids && <div className={row}><span>No bids yet. Yours would be the first.</span></div>}
      {lot.seller_name && (
        <div className={`${row} text-ink-2`}>
          <span className="min-w-0 truncate">Sold by {lot.seller_name}</span>
          {lot.seller_verified && <span className="flex shrink-0 items-center gap-1 text-[14px] font-medium text-ok-fg"><BadgeCheck size={15} className="self-center" aria-hidden="true" />Verified</span>}
        </div>
      )}
    </div>
  );
}

function OnStage({ lot, lots }) {
  const f = lotFacts(lot);
  const next = f.bids > 0 ? f.price + Number(lot.bid_increment || 1) : f.price;
  const href = `/auctions/${f.id}`;
  return (
    <div className={STAGE} data-testid="stage">
      <Link to={href} aria-label={lot.title} className={`relative block min-h-0 overflow-hidden bg-wash ${PHOTO}`}>
        {lots.map((l) => <div key={l._id} data-on={l === lot} className="stage-photo absolute inset-0"><LotPhoto listing={l} eager className="h-full w-full" /></div>)}
      </Link>
      <div key={f.id} className="hero-rise flex min-h-0 flex-col gap-4 p-5 sm:p-7">
        <div>
          <div className="text-[15px] text-ink-2">{[lot.city, f.condition].filter(Boolean).join(" · ")}</div>
          <h3 className="m-0 mt-1 line-clamp-2 text-[26px] font-bold leading-[1.15] tracking-[-0.02em]"><Link to={href} className="text-ink decoration-2 underline-offset-4 hover:text-ink hover:underline">{lot.title}</Link></h3>
        </div>
        <div>
          <div className="text-[15px] text-ink-2" data-testid="stage-label">{f.priceLabel}{f.bids > 0 && !f.fixed && ` · ${f.bidCount}`}</div>
          <Price size="xl" amount={f.price} live={lot.justBid} className="mt-1" />
        </div>
        {!f.fixed && <TimerBoxes endTime={lot.end_time} />}
        <StageActivity lot={lot} facts={f} />
        <div className="mt-auto flex flex-col gap-2.5">
          <Link to={href} className={`${BTN} bg-red text-white hover:bg-red-deep hover:text-white`} data-testid="stage-bid">{f.fixed ? "Buy it now" : `Bid ${formatPrice(next)}`}</Link>
          {!f.fixed && lot.buy_it_now_price > 0 && <Link to={href} className={`${BTN} bg-ink text-on-ink hover:bg-ink-2 hover:text-on-ink`}>Buy it now for {formatPrice(lot.buy_it_now_price)}</Link>}
        </div>
      </div>
    </div>
  );
}

function EmptyStage({ loading }) {
  return (
    <div className={STAGE} data-testid="stage-empty">
      {loading ? <div className={`bg-wash motion-safe:animate-pulse ${PHOTO}`} aria-hidden="true" /> : <img src={HERO_PHOTO.src} alt={HERO_PHOTO.alt} className={`w-full object-cover ${PHOTO}`} />}
      <div className="flex flex-col justify-end gap-4 p-5 sm:p-7">
        {!loading && (
          <>
            <h2 className="type-section m-0">The stage is free</h2>
            <p className="m-0 text-[17px] text-ink-2">No lots are open right now. List something and it will be one of the first buyers see.</p>
            <Link to="/create-listing" className={`${BTN} bg-red text-white hover:bg-red-deep hover:text-white`}>Sell an item</Link>
          </>
        )}
      </div>
    </div>
  );
}

function StripItem({ lot, on, order, auto, onPick, onDone }) {
  const f = lotFacts(lot);
  return (
    <button type="button" onClick={onPick} aria-pressed={on} aria-label={`Show ${lot.title}`} data-testid="strip-lot" style={{ animationDelay: `${400 + order * 80}ms` }}
      className={`hero-row relative flex w-[230px] shrink-0 items-center gap-3 overflow-hidden rounded-xl p-2.5 text-left transition-colors duration-300 lg:w-auto lg:min-w-0 lg:flex-1 min-[1700px]:min-h-0 min-[1700px]:gap-4 ${on ? "bg-red text-white" : "bg-card text-ink hover:bg-wash"}`}>
      <LotPhoto listing={lot} className="h-[68px] w-[76px] shrink-0 rounded-md min-[1700px]:h-full min-[1700px]:w-[124px]" />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[14px] min-[1700px]:line-clamp-2 min-[1700px]:whitespace-normal min-[1700px]:text-[15px] min-[1700px]:leading-[1.3]">{lot.title}</span>
        <Price amount={f.price} live={lot.justBid} className="text-[20px]" />
        <span className="block truncate text-[14px]">{on ? "On stage now" : <LotStatus listing={lot} facts={f} />}</span>
      </span>
      {on && auto && <span className="stage-bar absolute inset-x-0 bottom-0 h-1 bg-white" data-testid="stage-bar" aria-hidden="true" onAnimationEnd={onDone} />}
    </button>
  );
}

export default function LiveStage({ lots, total = 0, loading = false, first = false }) {
  const [picked, setPicked] = useState(null);
  const [auto, setAuto] = useState(true);
  const [hover, setHover] = useState(false);
  const [focus, setFocus] = useState(false);
  const at = Math.max(0, lots.findIndex((l) => l._id === picked));
  const lot = lots[at];
  const Icon = auto ? Pause : Play;
  return (
    <section data-testid="stage-section">
      <div className={first ? "wrap pb-8 pt-7 sm:pb-10" : "wrap py-14 sm:py-20"} style={first ? { "--stage-off": "275px" } : undefined}>
        <div className="mb-6 flex flex-wrap items-baseline justify-between gap-x-10 gap-y-3">
          {first ? <h1 className="m-0 text-[clamp(42px,min(5.4vw,9vh),100px)] font-extrabold leading-[1.02] tracking-[-0.04em]">The bidding is open</h1> : <h2 className="type-page m-0">Ending soon</h2>}
          {total > 0 && <Link to="/auctions" className="text-[17px] font-semibold text-ink underline decoration-1 underline-offset-4 hover:text-ink hover:decoration-2">See all {total} lots</Link>}
        </div>
        <div className={`${hover || focus ? "stage-hold" : ""} ${lots.length > 1 ? "min-[1700px]:grid min-[1700px]:grid-cols-[minmax(0,1fr)_330px] min-[1700px]:gap-3" : ""}`} data-testid="stage-area"
          onPointerEnter={() => setHover(true)} onPointerLeave={() => setHover(false)}
          onFocus={(e) => setFocus(e.target.matches(":focus-visible"))} onBlur={() => setFocus(false)}>
          <div className="relative">
            {lot ? <OnStage lot={lot} lots={lots} /> : <EmptyStage loading={loading} />}
            {lots.length > 1 && (
              <button type="button" onClick={() => setAuto((a) => !a)} aria-label={auto ? "Stop changing lots" : "Keep changing lots"} title={auto ? "Stop changing lots" : "Keep changing lots"} data-testid="stage-pause"
                className="absolute bottom-4 left-4 hidden h-11 w-11 items-center justify-center rounded-md bg-card text-ink hover:bg-wash motion-safe:lg:flex"><Icon size={18} aria-hidden="true" /></button>
            )}
          </div>
          {lots.length > 1 && (
            <div role="group" aria-label="Lots closing next" className="no-scrollbar -mx-5 mt-3 flex gap-3 overflow-x-auto px-5 sm:-mx-8 sm:px-8 lg:mx-0 lg:px-0 min-[1700px]:mt-0 min-[1700px]:min-h-0 min-[1700px]:flex-col">
              {lots.map((l, i) => (
                <StripItem key={l._id} lot={l} on={i === at} order={i} auto={auto} onPick={() => { setPicked(l._id); setAuto(false); }} onDone={() => setPicked(lots[(i + 1) % lots.length]._id)} />
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
