/**
 * BidSlider - "set your highest bid" explained by doing. The visitor drags their limit and sees the bidding play out
 * against one other bidder. Uses the same steps and the same result as the server (constants.get_bid_increment and
 * the proxy rule in bidding.py): the winner pays one step more than the other limit, never above their own.
 */
import React, { useState } from "react";
import { Link } from "react-router-dom";
import { FlipPrice } from "./HangTag";

const START = 50;
const THEIRS = 90;
const MIN = 50;
const MAX = 150;
const FLOOR = 30; // bottom of the chart, so the opening bid still has some height
const TOP = 160;

const stepAt = (p) => (p < 25 ? 1 : p < 100 ? 5 : p < 250 ? 10 : 25);
const y = (p) => `${((p - FLOOR) / (TOP - FLOOR)) * 100}%`;

/** Price and leader once both limits have been bid, plus every step on the way up. */
export function playOut(mine, theirs = THEIRS, start = START) {
  const win = mine > theirs;
  const low = Math.min(mine, theirs);
  const price = Math.max(start, Math.min(low + stepAt(low), Math.max(mine, theirs)));
  const steps = [];
  for (let p = start; p < price; p += stepAt(p)) steps.push(p);
  steps.push(price);
  return { win, price, steps: steps.map((p, i) => ({ p, mine: (steps.length - 1 - i) % 2 === 0 ? win : !win })) };
}

export default function BidSlider() {
  const [mine, setMine] = useState(120);
  const { win, price, steps } = playOut(mine);
  const under = mine - price;
  return (
    <section className="bg-band text-on-band" data-testid="bid-slider">
      <div className="wrap grid gap-x-16 gap-y-10 py-14 sm:py-20 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:items-center">
        <div>
          <h2 className="type-page m-0">Set your max. We do the bidding.</h2>
          <p className="mb-0 mt-5 max-w-[520px] text-[18px] leading-[1.5] sm:text-[20px]">Say a guitar amp opens at $50, and someone else will go up to $90. Drag to choose the most you'd pay.</p>
          <div className="mt-8">
            <div className="flex items-baseline justify-between gap-4">
              <label htmlFor="bid-limit" className="text-[17px] font-semibold">Your highest bid</label>
              <span className="text-[34px] font-extrabold leading-none tabular-nums tracking-[-0.03em]" data-testid="slider-mine">${mine}</span>
            </div>
            <input id="bid-limit" type="range" min={MIN} max={MAX} step={5} value={mine} onChange={(e) => setMine(Number(e.target.value))} aria-valuetext={`$${mine}`}
              className="bid-range mt-3" style={{ "--fill": `${((mine - MIN) / (MAX - MIN)) * 100}%` }} data-testid="bid-range" />
          </div>
          <div className="mt-6 min-h-[132px]" aria-live="polite" data-testid="slider-result">
            <p className="m-0 flex flex-wrap items-baseline gap-x-3 text-[clamp(30px,3.2vw,48px)] font-extrabold leading-[1.1] tracking-[-0.03em]">
              {win ? "You win at" : "They lead at"} <FlipPrice amount={price} />
            </p>
            <p className="mb-0 mt-2 max-w-[520px] text-[17px] leading-[1.5]">
              {win ? (under > 0 ? `That's $${under} under your limit. You pay one step more than the other bidder, not your maximum.` : "Right at your limit. We never go past it.")
                : "We stop at your limit and tell you right away, so you can raise it or walk away."}
            </p>
          </div>
          <Link to="/how-it-works" className="mt-4 inline-block text-[17px] font-semibold text-on-band underline decoration-1 underline-offset-4 hover:text-on-band hover:decoration-2">See how bidding works</Link>
        </div>

        <div className="rounded-3xl bg-white/[0.07] p-5 sm:p-8">
          <div className="relative h-[300px] sm:h-[400px]" role="img" aria-label={`The bidding goes from $${START} to $${price} in ${steps.length} bids. ${win ? "You win." : "The other bidder leads."}`} data-testid="slider-chart">
            <div className="absolute inset-y-0 left-0 right-[84px] grid grid-cols-10 items-end gap-1 sm:right-[164px] sm:gap-3">
              {steps.map((s, i) => (
                <div key={`${i}${s.mine}`} className={`bid-step flex items-start justify-center rounded-t-[10px] pt-2 text-[13px] font-bold tabular-nums sm:rounded-t-[14px] sm:text-[16px] ${s.mine ? "bg-red text-white" : "bg-[#FFE4E1] text-[#1C1618]"}`}
                  style={{ height: y(s.p), animationDelay: `${i * 35}ms` }}>{s.p}</div>
              ))}
            </div>
            <div className="bid-limit absolute inset-x-0 border-t-2 border-dashed border-[#FFE4E1]" style={{ bottom: y(THEIRS) }}><span className="absolute bottom-1.5 left-0 text-[14px] font-semibold sm:text-[16px]">Their limit ${THEIRS}</span></div>
            <div className="bid-limit absolute inset-x-0 border-t-2 border-red" style={{ bottom: y(mine) }}><span className="absolute bottom-1.5 right-0 rounded-md bg-red px-2.5 py-1 text-[14px] font-bold text-white sm:text-[16px]"><span className="max-sm:hidden">Your limit </span><span className="sm:hidden">You </span>${mine}</span></div>
          </div>
          <div className="mt-5 flex flex-wrap gap-x-6 gap-y-2 text-[16px]">
            <span className="flex items-center gap-2"><span className="h-4 w-4 rounded-[5px] bg-red" aria-hidden="true" />BidCa bidding for you</span>
            <span className="flex items-center gap-2"><span className="h-4 w-4 rounded-[5px] bg-[#FFE4E1]" aria-hidden="true" />The other bidder</span>
          </div>
        </div>
      </div>
    </section>
  );
}
