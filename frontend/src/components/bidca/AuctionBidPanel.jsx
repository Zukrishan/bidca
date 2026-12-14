/**
 * AuctionBidPanel - price, countdown, bid box, Buy It Now, offer, watch and snipe actions.
 * Props: listing (API listing), isWatching, onWatch(), onChanged() (refetch after an action),
 *        requireAuth() -> true when signed in (otherwise navigates to /login).
 */
import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { Heart, Timer, Tag, HandCoins } from "lucide-react";
import { API, useAuth, formatApiErrorDetail, formatCAD } from "../../App";
import Countdown from "./Countdown";
import useCountdown from "../../hooks/useCountdown";
import StatusPill from "./StatusPill";
import { formatDate, maskName } from "../../lib/format";
import { ConfirmDialog, SnipeDialog, OfferDialog } from "./AuctionDialogs";

const OUTLINE = "flex h-[46px] flex-[1_1_140px] items-center justify-center gap-2 rounded-xl border border-line-strong bg-white font-semibold text-ink hover:bg-wash";

export default function AuctionBidPanel({ listing, isWatching, onWatch, onChanged, requireAuth }) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const { ended: timeUp } = useCountdown(listing.end_time);
  const isFixed = listing.listing_type === "fixed_price";
  const live = listing.status === "active" && !timeUp;
  const current = Number(listing.current_bid || listing.starting_bid || 0);
  const increment = Number(listing.bid_increment || 1);
  const minBid = listing.bid_count > 0 ? current + increment : current;
  const mine = user && listing.highest_bidder_id === user._id;

  const [amount, setAmount] = useState(String(minBid));
  const [confirm, setConfirm] = useState(null); // "bid" | "buy"
  const [busy, setBusy] = useState(false);
  const [snipe, setSnipe] = useState(false);
  const [offer, setOffer] = useState(false);
  const [touched, setTouched] = useState(false);
  useEffect(() => { if (!touched) setAmount(String(minBid)); }, [minBid, touched]);

  const parsed = parseFloat(String(amount).replace(/,/g, ""));
  const bidError = !(parsed >= minBid) ? `Enter ${formatCAD(minBid)} or more` : "";

  const submitBid = (e) => {
    e?.preventDefault();
    if (!requireAuth()) return;
    if (bidError) { toast.error(bidError); return; }
    setConfirm("bid");
  };
  const doBid = async () => {
    setBusy(true);
    try {
      const { data } = await axios.post(`${API}/listings/${listing._id}/bid`, { max_bid: parsed });
      toast.success(data.message || "Bid placed");
      setConfirm(null); setTouched(false); onChanged();
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Bid failed");
      setConfirm(null); onChanged();
    } finally { setBusy(false); }
  };
  const doBuy = async () => {
    setBusy(true);
    try {
      const { data } = await axios.post(`${API}/listings/${listing._id}/buy-now`);
      toast.success(data.message || "Purchased");
      setConfirm(null); onChanged();
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not complete purchase");
      setConfirm(null);
    } finally { setBusy(false); }
  };

  const binPrice = listing.buy_it_now_price ? Number(listing.buy_it_now_price) : null;
  const guard = (fn) => () => { if (requireAuth()) fn(); };
  const sold = ["sold"].includes(listing.status);

  return (
    <div className="rounded-[20px] border border-[#e6e6e6] p-5 sm:p-6">
      <div className="flex items-end justify-between gap-4">
        <div>
          <div className="text-[13px] text-ink-3">{isFixed ? "Price" : sold ? "Sold for" : "Current bid"}</div>
          <div className="mt-0.5 font-mono text-[32px] font-semibold tracking-[-0.02em] sm:text-[40px]" data-testid="current-bid">{formatCAD(sold && listing.sold_price ? listing.sold_price : current)}</div>
          {!isFixed && (
            <div className="mt-0.5 text-[13px] text-ink-2">
              {listing.bid_count} {listing.bid_count === 1 ? "bid" : "bids"}{listing.highest_bidder_name ? ` · leading: ${mine ? "you" : maskName(listing.highest_bidder_name)}` : ""}
            </div>
          )}
        </div>
        {!isFixed && (
          <div className="text-right">
            <div className="text-[13px] text-ink-3">{live ? "Time left" : "Status"}</div>
            <div className="mt-1 text-[22px] font-semibold">
              {live ? <Countdown endTime={listing.end_time} className="text-[22px] font-semibold" /> : <StatusPill status={sold ? "sold" : listing.status === "unsold" ? "unsold" : "ended"} />}
            </div>
            {listing.end_time && <div className="mt-1 text-xs text-ink-3">{live ? "Ends" : "Ended"} {formatDate(listing.end_time, { time: true })}</div>}
          </div>
        )}
      </div>

      {!live && (
        <p className="mb-0 mt-5 rounded-xl bg-surface p-4 text-sm text-ink-2" role="status">
          {sold ? "This item has sold." : "This listing has ended. Bidding is closed."}
          {mine && " You were the highest bidder: check your dashboard for next steps."}
        </p>
      )}

      {live && !isFixed && (
        <>
          <div className="my-5 h-px bg-line" />
          {mine && <p className="mb-3 mt-0 rounded-lg bg-ok-bg px-3 py-2 text-sm font-medium text-ok-fg" role="status">You are the highest bidder.</p>}
          <form onSubmit={submitBid}>
            <label htmlFor="maxbid" className="text-sm font-semibold">Your maximum bid</label>
            <div className="mt-2 flex gap-2.5">
              <div className="flex h-[52px] min-w-0 flex-1 items-center gap-1.5 rounded-xl border-[1.5px] border-ink px-3.5 focus-within:ring-2 focus-within:ring-ink/20">
                <span className="font-mono text-ink-3">$</span>
                <input id="maxbid" inputMode="decimal" value={amount} onChange={(e) => { setTouched(true); setAmount(e.target.value); }}
                  className="min-w-0 flex-1 border-0 bg-transparent font-mono text-lg font-semibold outline-none" aria-describedby="bid-help" />
              </div>
              <button type="submit" className="h-[52px] rounded-xl bg-red px-5 text-base font-semibold text-white hover:bg-red-text sm:px-6">Place bid</button>
            </div>
            <p id="bid-help" className="mb-0 mt-2.5 text-[13px] text-ink-2">
              Enter <strong className="font-mono">{formatCAD(minBid)}</strong> or more. We bid for you in {formatCAD(increment)} steps, only as high as needed, up to your maximum.
            </p>
          </form>
        </>
      )}

      {live && (
        <div className="mt-[18px] flex flex-wrap gap-2.5">
          {binPrice && (
            <button type="button" onClick={guard(() => setConfirm("buy"))} className="flex h-[46px] w-full items-center justify-center gap-2 rounded-xl bg-ink font-semibold text-white hover:bg-ink/85">
              <Tag size={18} aria-hidden="true" />{isFixed ? "Buy now" : "Buy It Now"} <span className="font-mono">{formatCAD(binPrice)}</span>
            </button>
          )}
          {listing.accepts_best_offer && (
            <button type="button" onClick={guard(() => setOffer(true))} className={OUTLINE}><HandCoins size={18} aria-hidden="true" />Make offer</button>
          )}
          <button type="button" onClick={onWatch} aria-pressed={isWatching} className={OUTLINE}>
            <Heart size={18} aria-hidden="true" className={isWatching ? "fill-red text-red" : ""} />{isWatching ? "Watching" : "Watch"}
          </button>
          {!isFixed && <button type="button" onClick={guard(() => setSnipe(true))} className={OUTLINE}><Timer size={18} aria-hidden="true" />Snipe at the end</button>}
        </div>
      )}
      {!live && (
        <div className="mt-4 flex"><button type="button" onClick={onWatch} aria-pressed={isWatching} className={OUTLINE}>
          <Heart size={18} aria-hidden="true" className={isWatching ? "fill-red text-red" : ""} />{isWatching ? "Watching" : "Watch"}
        </button></div>
      )}

      <ConfirmDialog open={confirm === "bid"} onOpenChange={(o) => !o && setConfirm(null)} title="Confirm your bid"
        description={`You are setting a maximum bid of ${formatCAD(parsed || 0)} on this item. Bids are binding. BidCa does not process payments: you arrange payment with the seller if you win.`}
        confirmLabel="Place bid" onConfirm={doBid} busy={busy} />
      <ConfirmDialog open={confirm === "buy"} onOpenChange={(o) => !o && setConfirm(null)} title="Buy it now"
        description={`Buy this item for ${formatCAD(binPrice || 0)}? The listing closes immediately and you arrange payment and pickup with the seller.`}
        confirmLabel="Buy now" onConfirm={doBuy} busy={busy} />
      <SnipeDialog key={`s${minBid}`} open={snipe} onOpenChange={setSnipe} listingId={listing._id} defaultAmount={minBid} onDone={onChanged} />
      <OfferDialog open={offer} onOpenChange={setOffer} listingId={listing._id} price={formatCAD(current)} onDone={onChanged} />
    </div>
  );
}
