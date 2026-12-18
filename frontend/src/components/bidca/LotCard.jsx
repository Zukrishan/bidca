/**
 * LotCard - auction listing card linking to /auctions/:id.
 * Props: listing (API listing: id, title, images[], current_bid, starting_bid, bid_count, end_time, city,
 *        listing_type, buy_it_now_price, status, watchers_count, seller_verified), variant ("grid" default = image on top, 4:3;
 *        "compact" = 132px square image on the left, text on the right), className.
 */
import React from "react";
import { Link } from "react-router-dom";
import { BadgeCheck, ImageOff } from "lucide-react";
import Countdown from "./Countdown";
import Price from "./Price";
import { formatCAD } from "../../App";

function Thumb({ src, alt, className }) {
  return (
    <div className={`overflow-hidden bg-[#eee] ${className}`}>
      {src ? (
        <img src={src} alt={alt} loading="lazy" className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]" />
      ) : (
        <div className="flex h-full w-full items-center justify-center text-ink-3"><ImageOff size={24} strokeWidth={1.75} /></div>
      )}
    </div>
  );
}

function SellerVerified() {
  return (
    <span className="inline-flex items-center gap-1 text-[13px] font-semibold text-ok-fg" data-testid="lot-verified">
      <BadgeCheck size={14} aria-hidden="true" />Verified seller
    </span>
  );
}

export default function LotCard({ listing, variant = "grid", className = "" }) {
  if (!listing) return null;
  const { title, images, current_bid, starting_bid, bid_count = 0, end_time, city, buy_it_now_price, status, seller_verified } = listing;
  const id = listing._id ?? listing.id;
  const fixed = listing.listing_type === "fixed_price";
  const price = fixed ? (buy_it_now_price || starting_bid || 0) : (current_bid || starting_bid || 0);
  const ended = status && status !== "active";
  const meta = (fixed ? ["Buy it now", city] : [
    `${bid_count} ${bid_count === 1 ? "bid" : "bids"}`,
    city,
    buy_it_now_price ? `Buy It Now ${formatCAD(buy_it_now_price)}` : null,
  ]).filter(Boolean).join(" · ");

  if (variant === "compact") {
    return (
      <Link to={`/auctions/${id}`} className={`group flex items-center gap-[18px] text-ink hover:text-ink ${className}`} data-testid="lot-card">
        <Thumb src={images?.[0]} alt={title} className="h-[132px] w-[132px] flex-none rounded-xl max-sm:h-24 max-sm:w-24" />
        <div className="min-w-0">
          {city && <div className="text-xs uppercase tracking-[0.08em] text-ink-3">{city}</div>}
          <div className="mt-1.5 line-clamp-2 text-[17px] font-semibold leading-[1.35]">{title}</div>
          <div className="mt-2.5 flex flex-wrap items-baseline gap-x-3.5 gap-y-1">
            <Price amount={price} />
            {fixed ? <span className="text-[13px] text-ink-2">Buy it now</span> : <span className="text-[13px] text-ink-2">{bid_count} {bid_count === 1 ? "bid" : "bids"}</span>}
            {end_time && !ended && !fixed && <Countdown endTime={end_time} className="text-[13px]" />}
          </div>
          {seller_verified && <div className="mt-1.5"><SellerVerified /></div>}
        </div>
      </Link>
    );
  }

  return (
    <Link to={`/auctions/${id}`} className={`group block text-ink hover:text-ink ${className}`} data-testid="lot-card">
      <Thumb src={images?.[0]} alt={title} className="aspect-[4/3] rounded-[14px]" />
      <div className="mt-3.5 line-clamp-2 text-base font-semibold leading-[1.35]">{title}</div>
      <div className="mt-2 flex items-baseline justify-between gap-3">
        <Price amount={price} />
        {!fixed && end_time && (ended ? <span className="font-mono text-sm text-ink-3">Ended</span> : <Countdown endTime={end_time} className="text-sm" />)}
        {fixed && ended && <span className="font-mono text-sm text-ink-3">Ended</span>}
      </div>
      <div className="mt-1 truncate text-[13px] text-ink-3">{meta}</div>
      {seller_verified && <div className="mt-1"><SellerVerified /></div>}
    </Link>
  );
}
