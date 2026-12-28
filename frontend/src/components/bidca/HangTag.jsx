/**
 * HangTag - a paper price tag with a punched hole. The digits that change flip, and the tag swings, when a real bid lands.
 * Props: lot (API listing with live price), tilt (degrees), className, style. Always cream paper, in both themes.
 */
import React from "react";
import { LotStatus } from "./LotCard";
import { formatPrice, lotFacts } from "../../lib/format";

export function FlipPrice({ amount, className = "" }) {
  const text = formatPrice(amount);
  return (
    <span className={`inline-flex overflow-hidden tabular-nums ${className}`} aria-label={text}>
      {[...text].map((c, i) => <span key={`${text.length - i}${c}`} aria-hidden="true" className="tick-in inline-block">{c}</span>)}
    </span>
  );
}

export default function HangTag({ lot, tilt = 0, className = "", style }) {
  const f = lotFacts(lot);
  return (
    <span key={f.price} style={{ "--tilt": `${tilt}deg`, ...style }} data-testid="hang-tag"
      className={`hang-tag inline-flex items-center gap-2 whitespace-nowrap rounded-[14px] bg-[#FFF6F2] py-2 pl-2.5 pr-3.5 text-[#1C1618] sm:gap-3 sm:py-2.5 sm:pl-3 sm:pr-5 shadow-[0_10px_24px_rgba(70,0,6,0.35)] ${className}`}>
      <span aria-hidden="true" className="h-3.5 w-3.5 shrink-0 rounded-full bg-hero shadow-[inset_0_2px_3px_rgba(70,0,6,0.5)]" />
      <span>
        <FlipPrice amount={f.price} className="text-[20px] font-extrabold sm:text-[26px] leading-none tracking-[-0.03em] xl:text-[34px]" />
        <span className="mt-1 block text-[13px] font-medium leading-none sm:text-[14px] [&_*]:!text-[#1C1618]"><LotStatus listing={lot} facts={f} />{f.bids > 0 && !f.fixed && <span className="max-sm:hidden"> · {f.bidCount}</span>}</span>
      </span>
    </span>
  );
}
