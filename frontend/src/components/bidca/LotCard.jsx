/**
 * One lot, linking to /auctions/:id, in three shapes:
 * LotCard (default) for grids, LotRow for list view, LotTile (photo with a caption bar) for the home page mosaic.
 * Props: listing (API listing), className. Titles, labels and prices all come from lotFacts() so they always agree.
 */
import React from "react";
import { Link } from "react-router-dom";
import { BadgeCheck, ImageOff } from "lucide-react";
import Countdown from "./Countdown";
import Price from "./Price";
import { formatPrice, lotFacts } from "../../lib/format";

export function LotPhoto({ listing, className = "", eager = false, alt = "" }) {
  const src = listing.images?.[0];
  return (
    <div className={`overflow-hidden bg-wash ${className}`}>
      {src ? (
        <img src={src} alt={alt} loading={eager ? "eager" : "lazy"} className="h-full w-full object-cover transition-transform duration-500 ease-out motion-safe:group-hover:scale-[1.03]" />
      ) : (
        <div className="flex h-full w-full items-center justify-center text-ink-3"><ImageOff size={24} strokeWidth={1.75} aria-hidden="true" /></div>
      )}
    </div>
  );
}

/** "1d 3h left", "Buy it now" or "Ended". */
export function LotStatus({ listing, facts, className = "" }) {
  if (facts.ended) return <span className={className}>Ended</span>;
  if (facts.fixed || !listing.end_time) return <span className={className}>Buy it now</span>;
  return <span className={`whitespace-nowrap ${className}`}><Countdown endTime={listing.end_time} short className="font-semibold" /> left</span>;
}

export default function LotCard({ listing, className = "" }) {
  if (!listing) return null;
  const f = lotFacts(listing);
  return (
    <Link to={`/auctions/${f.id}`} className={`group flex min-w-0 flex-col overflow-hidden rounded-2xl bg-card text-ink hover:text-ink ${className}`} data-testid="lot-card">
      <LotPhoto listing={listing} className="aspect-[4/3]" />
      <div className="flex flex-1 flex-col p-3.5 sm:p-4">
        <div className="text-[14px] text-ink-2"><LotStatus listing={listing} facts={f} /></div>
        <div className="mb-3 mt-1 line-clamp-2 text-[16px] font-semibold leading-[1.3] decoration-1 underline-offset-4 group-hover:underline sm:text-[17px]">{listing.title}</div>
        <div className="mt-auto">
          <div className="text-[13px] text-ink-3"><span data-testid="lot-price-label">{f.priceLabel}</span>{f.bids > 0 && !f.fixed && ` · ${f.bidCount}`}</div>
          <Price amount={f.price} live={listing.justBid} className="mt-0.5" />
          <div className="mt-1 text-[14px] text-ink-3">
            {[listing.city, !f.fixed && listing.buy_it_now_price ? `Buy now ${formatPrice(listing.buy_it_now_price)}` : null].filter(Boolean).join(" · ")}
          </div>
          {listing.seller_verified && (
            <div className="mt-1.5 flex items-center gap-1 text-[14px] font-medium text-ok-fg" data-testid="lot-verified"><BadgeCheck size={15} aria-hidden="true" />Verified seller</div>
          )}
        </div>
      </div>
    </Link>
  );
}

export function LotRow({ listing, className = "" }) {
  const f = lotFacts(listing);
  return (
    <Link
      to={`/auctions/${f.id}`}
      className={`group grid grid-cols-[88px_minmax(0,1fr)] items-center gap-x-4 rounded-2xl bg-card p-2.5 pr-4 text-ink hover:text-ink sm:grid-cols-[128px_minmax(0,1fr)_110px_130px] sm:gap-x-6 sm:pr-6 ${className}`}
      data-testid="lot-row"
    >
      <LotPhoto listing={listing} className="aspect-square rounded-lg sm:aspect-[4/3]" />
      <div className="min-w-0">
        <div className="line-clamp-2 text-[16px] font-semibold leading-[1.25] decoration-1 underline-offset-4 group-hover:underline sm:text-[18px]">{listing.title}</div>
        <div className="mt-1 truncate text-[14px] text-ink-3">{[listing.city, f.condition].filter(Boolean).join(" · ")}</div>
        <div className="mt-1.5 flex items-baseline justify-between gap-3 sm:hidden"><Price amount={f.price} live={listing.justBid} className="text-[21px]" /><LotStatus listing={listing} facts={f} className="text-[14px]" /></div>
      </div>
      <LotStatus listing={listing} facts={f} className="hidden text-[15px] sm:block" />
      <div className="hidden text-right sm:block">
        <Price amount={f.price} live={listing.justBid} />
        <div className="text-[14px] text-ink-3">{f.bids > 0 && !f.fixed ? f.bidCount : f.priceLabel}</div>
      </div>
    </Link>
  );
}

export function LotTile({ listing, className = "" }) {
  const f = lotFacts(listing);
  return (
    <Link to={`/auctions/${f.id}`} className={`group flex min-w-0 flex-col overflow-hidden rounded-2xl bg-card text-ink hover:text-ink ${className}`} data-testid="lot-tile">
      <LotPhoto listing={listing} className="min-h-0 flex-1" />
      <div className="flex flex-col gap-x-4 gap-y-1.5 px-3.5 py-3 sm:flex-row sm:items-end sm:justify-between sm:px-5 sm:py-4">
        <div className="min-w-0">
          <div className="line-clamp-2 font-semibold leading-[1.25] decoration-1 underline-offset-4 group-hover:underline sm:text-[18px]">{listing.title}</div>
          <div className="mt-1 text-[14px] text-ink-2">{listing.city} · <LotStatus listing={listing} facts={f} /></div>
        </div>
        <Price amount={f.price} live={listing.justBid} className="shrink-0 sm:text-[28px]" />
      </div>
    </Link>
  );
}
