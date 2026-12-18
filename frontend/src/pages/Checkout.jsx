/** Checkout - post-win page (/purchases/:transactionId): arrange delivery, pay seller directly, leave feedback. Implements Checkout.dc.html. */
import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { Check, ShieldAlert } from "lucide-react";
import { API, useAuth, formatCAD, formatApiErrorDetail } from "../App";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";
import Field from "../components/bidca/Field";
import Spinner from "../components/bidca/Spinner";
import { RATINGS, RatingMark } from "../components/bidca/Reputation";
import { formatDate } from "../lib/format";

import usePageTitle from "../hooks/usePageTitle";
const RATING_OUTCOME = { completed: "positive", disputed: "neutral", failed: "negative" };
const mono = "font-mono tabular-nums";
const card = "rounded-[20px] border border-line p-6 sm:p-7";
const initials = (n) => (n || "?").split(/\s+/).map((p) => p[0]).slice(0, 2).join("").toUpperCase();

export default function Checkout() {
  usePageTitle("Your purchase");
  const { transactionId } = useParams();
  const { user } = useAuth();
  const [t, setT] = useState(null);
  const [error, setError] = useState(null);
  const [method, setMethod] = useState("pickup");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [rating, setRating] = useState("");
  const [comment, setComment] = useState("");
  const [sending, setSending] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      const { data } = await axios.get(`${API}/transactions/${transactionId}`);
      setT(data);
      if (data.delivery_method) setMethod(data.delivery_method);
      setNote(data.buyer_note || "");
    } catch (e) {
      setError(e.response?.status === 403 || e.response?.status === 404 ? "notfound" : "failed");
    }
  }, [transactionId]);

  useEffect(() => {
    load();
  }, [load]);

  let body;
  if (error === "notfound") {
    body = <Message title="We could not find that purchase" text="It may not exist, or it belongs to another account." />;
  } else if (error) {
    body = <Message title="Something went wrong" text="We could not load this page." action={<button type="button" onClick={load} className="h-11 rounded-full bg-ink px-6 text-sm font-semibold text-white">Try again</button>} />;
  } else if (!t) {
    body = <div className="flex justify-center py-32"><Spinner size={28} /></div>;
  } else {
    const isSeller = !!user && t.seller?.id === user._id;
    const listing = t.listing || {};
    const canShip = listing.shipping_cost != null;
    const shipCost = method === "ship" && canShip ? Number(listing.shipping_cost) : 0;
    const total = Number(t.amount || 0) + shipCost;
    const other = isSeller ? t.buyer : t.seller;
    const arranged = !!t.delivery_method;
    const step = t.my_feedback_left ? 4 : arranged ? 3 : 2;

    const steps = [
      ["01", "Won"],
      ["02", isSeller ? "Buyer arranges delivery" : "Arrange delivery"],
      ["03", isSeller ? "Get paid directly" : "Pay seller directly"],
      ["04", "Leave feedback"],
    ];

    const saveDelivery = async (e) => {
      e.preventDefault();
      setSaving(true);
      try {
        await axios.put(`${API}/transactions/${t._id}/delivery`, { delivery_method: method, buyer_note: note });
        toast.success("Sent to the seller");
        await load();
      } catch (err) {
        toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not save your choice");
      } finally {
        setSaving(false);
      }
    };

    const sendFeedback = async (e) => {
      e.preventDefault();
      if (!rating) return toast.error("Choose how it went: Completed, Disputed or Didn't complete");
      if (!comment.trim()) return toast.error("Add a short comment");
      setSending(true);
      try {
        await axios.post(`${API}/transactions/${t._id}/feedback`, { rating, comment: comment.trim() });
        toast.success("Thanks for your rating");
        await load();
      } catch (err) {
        if (err.response?.status === 409) await load();
        toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not submit your rating");
      } finally {
        setSending(false);
      }
    };

    body = (
      <div className="mx-auto w-full max-w-[1120px] px-5 pb-20 pt-10 sm:px-8 sm:pt-12">
        <div className="flex flex-wrap items-center gap-6 sm:gap-8">
          <div className="h-28 w-28 flex-none overflow-hidden rounded-[20px] bg-wash sm:h-40 sm:w-40">
            {listing.images?.[0] && <img src={listing.images[0]} alt={listing.title} className="h-full w-full object-cover" />}
          </div>
          <div className="min-w-[240px] flex-1">
            <span className="inline-flex items-center gap-2 rounded-full bg-ok-bg px-3 py-1.5 text-[13px] font-semibold text-ok-fg">
              <Check size={14} strokeWidth={2.4} aria-hidden="true" />{isSeller ? "Sold" : "You won"}
            </span>
            <h1 className="mt-3 font-display text-3xl font-extrabold leading-[1.1] tracking-[-0.03em] sm:text-[38px]">{listing.title || "Item"}</h1>
            <p className="mt-2.5 text-ink-2">
              {isSeller ? "Sold" : "Won"} for <strong className={`${mono} text-ink`}>{formatCAD(t.amount)}</strong>
              {listing.bid_count ? ` against ${listing.bid_count} bid${listing.bid_count === 1 ? "" : "s"}` : ""}
              {t.created_at ? ` · ${formatDate(t.created_at, { time: true })}` : ""}
            </p>
          </div>
        </div>

        <ol className="m-0 mt-10 grid list-none grid-cols-2 gap-y-4 border-t-2 border-line p-0 text-sm sm:grid-cols-4" aria-label="Progress">
          {steps.map(([n, label], i) => {
            const idx = i + 1;
            const state = idx < step ? "done" : idx === step ? "on" : "todo";
            return (
              <li key={n} aria-current={state === "on" ? "step" : undefined} className={`-mt-0.5 border-t-2 pr-3 pt-3.5 ${state === "todo" ? "border-line" : state === "on" ? "border-red" : "border-ink"}`}>
                <div className={`font-mono text-xs ${state === "on" ? "text-red-text" : "text-ink-3"}`}>{n}</div>
                <div className={`mt-1 font-semibold ${state === "todo" ? "text-ink-3" : "text-ink"}`}>{label}</div>
              </li>
            );
          })}
        </ol>

        <div className="mt-10 grid items-start gap-8 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
          <div className="flex flex-col gap-6">
            <section className={card}>
              {isSeller ? (
                <>
                  <h2 className="m-0 font-display text-[22px] font-bold">Buyer's delivery choice</h2>
                  {arranged ? (
                    <div className="mt-4 text-[15px]">
                      <p className="m-0"><strong>{t.delivery_method === "ship" ? "Ship to buyer" : "Local pickup"}</strong></p>
                      {t.buyer_note && <p className="mt-3 whitespace-pre-wrap rounded-xl bg-surface p-4 leading-relaxed text-ink-2">{t.buyer_note}</p>}
                    </div>
                  ) : (
                    <p className="mt-3 text-[15px] text-ink-2">The buyer has not chosen pickup or shipping yet. You will get a notification when they do.</p>
                  )}
                </>
              ) : (
                <form onSubmit={saveDelivery}>
                  <h2 className="m-0 font-display text-[22px] font-bold">How do you want it?</h2>
                  <div role="radiogroup" aria-label="Delivery" className="mt-[18px] grid gap-3 sm:grid-cols-2">
                    <label className={`flex cursor-pointer items-start gap-3 rounded-[14px] p-[18px] ${method === "pickup" ? "border-[1.5px] border-ink" : "border border-line-strong"}`}>
                      <input type="radio" name="delivery" checked={method === "pickup"} onChange={() => setMethod("pickup")} className="mt-1 accent-ink" />
                      <span><strong className="block">Local pickup</strong><span className="text-sm text-ink-3">{[listing.shipping_from || listing.city, "free"].filter(Boolean).join(" · ")}</span></span>
                    </label>
                    {canShip && (
                      <label className={`flex cursor-pointer items-start gap-3 rounded-[14px] p-[18px] ${method === "ship" ? "border-[1.5px] border-ink" : "border border-line-strong"}`}>
                        <input type="radio" name="delivery" checked={method === "ship"} onChange={() => setMethod("ship")} className="mt-1 accent-ink" />
                        <span><strong className="block">Ship to me</strong><span className="text-sm text-ink-3">+ <span className="font-mono">{formatCAD(listing.shipping_cost)}</span></span></span>
                      </label>
                    )}
                  </div>
                  <Field as="textarea" rows={3} label={`Message to ${t.seller?.full_name?.split(" ")[0] || "the seller"}`} className="mt-5" value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000}
                    placeholder={method === "ship" ? "Your shipping address and a good time to reach you" : "When could you pick it up?"} inputClassName="py-3" />
                  <button type="submit" disabled={saving} className="mt-4 h-[50px] rounded-xl bg-ink px-6 font-semibold text-white hover:bg-ink-2 disabled:opacity-60">
                    {saving ? "Sending..." : arranged ? "Update seller" : "Send to seller"}
                  </button>
                  {arranged && <p className="mt-3 text-[13px] text-ok-fg">Your choice has been sent to the seller.</p>}
                </form>
              )}
              <div className="mt-5 flex gap-3 rounded-xl bg-warn-bg p-4 text-sm leading-relaxed text-warn-fg" role="note">
                <ShieldAlert size={18} className="mt-0.5 flex-none" aria-hidden="true" />
                <p className="m-0"><strong>BidCa doesn't handle payment.</strong> {isSeller ? "The buyer pays you directly" : "Pay the seller directly"}, in person or by Interac e-Transfer, once you have both agreed how to hand over the item. There is no payment form on this site. <Link to="/safety" className="underline">Safety tips</Link></p>
              </div>
            </section>

            {t.my_feedback_left ? (
              <section className={card} data-testid="feedback-sent">
                <h2 className="m-0 font-display text-[22px] font-bold">Rating sent</h2>
                <p className="mt-2 text-[15px] text-ink-2">Thanks for rating {other?.full_name}. Your rating and comment are now public on their profile.</p>
                {RATING_OUTCOME[t.status] && (
                  <p className="mb-0 mt-3 flex flex-wrap items-center gap-2 text-sm text-ink-2">This exchange is now marked <RatingMark rating={RATING_OUTCOME[t.status]} /></p>
                )}
              </section>
            ) : (
              <section className={card}>
                <form onSubmit={sendFeedback}>
                  <h2 className="m-0 font-display text-[22px] font-bold">Rate {other?.full_name?.split(" ")[0]}</h2>
                  <p className="mb-0 mt-2 text-sm text-ink-2">One rating each per exchange. Your comment is shown on their public profile.</p>
                  <fieldset className="m-0 mt-[18px] border-0 p-0">
                    <legend className="p-0 text-sm font-semibold">How did it go?</legend>
                    <div className="mt-2.5 grid gap-2 sm:grid-cols-3" role="radiogroup" aria-label="Rating">
                      {Object.entries(RATINGS).map(([key, r]) => (
                        <button key={key} type="button" role="radio" aria-checked={rating === key} onClick={() => setRating(key)} data-testid={`rate-${key}`}
                          className={`flex min-h-[64px] items-start gap-2.5 rounded-xl border p-3 text-left ${rating === key ? "border-[1.5px] border-ink bg-wash" : "border-line-strong bg-white hover:border-ink"}`}>
                          <r.Icon size={20} className={`mt-0.5 flex-none ${r.text}`} aria-hidden="true" />
                          <span>
                            <span className="block text-sm font-semibold">{r.label}</span>
                            <span className="block text-xs text-ink-3">{r.colour}: {r.hint}</span>
                          </span>
                        </button>
                      ))}
                    </div>
                  </fieldset>
                  <Field as="textarea" rows={3} label="Comment" required className="mt-[18px]" value={comment} onChange={(e) => setComment(e.target.value)}
                    placeholder={isSeller ? "How was the buyer to deal with?" : "How was the item and the seller?"} inputClassName="py-3" />
                  <button type="submit" disabled={sending} data-testid="submit-rating" className="mt-4 h-[50px] rounded-xl bg-red px-6 font-semibold text-white hover:bg-red-text disabled:opacity-60">
                    {sending ? "Submitting..." : "Submit rating"}
                  </button>
                </form>
              </section>
            )}
          </div>

          <aside className="flex flex-col gap-5">
            <section className="rounded-[20px] border border-line p-6">
              <h2 className="m-0 mb-4 text-xs font-medium uppercase tracking-[0.14em] text-ink-3">Order summary</h2>
              <dl className="m-0 grid grid-cols-[1fr_auto] gap-x-4 gap-y-3 text-[15px]">
                <dt>{isSeller ? "Sale price" : "Winning bid"}</dt><dd className={`m-0 ${mono}`}>{formatCAD(t.amount)}</dd>
                <dt>{method === "ship" && canShip ? "Shipping" : "Pickup"}</dt><dd className={`m-0 ${mono}`}>{formatCAD(shipCost)}</dd>
                <dt>BidCa fee</dt><dd className={`m-0 ${mono}`}>{formatCAD(0)}</dd>
                <dt className="border-t border-line pt-3 font-semibold">{isSeller ? "Buyer pays you" : "You pay the seller"}</dt>
                <dd className={`m-0 border-t border-line pt-3 text-lg font-semibold ${mono}`}>{formatCAD(total)}</dd>
              </dl>
            </section>
            <Link to={`/users/${other?.id}`} className="flex items-center gap-3.5 rounded-[20px] border border-line p-6 text-ink hover:text-ink">
              <span className="flex h-12 w-12 flex-none items-center justify-center rounded-full bg-ink font-bold text-white">{initials(other?.full_name)}</span>
              <span className="min-w-0 flex-1">
                <span className="block text-[11px] uppercase tracking-[0.14em] text-ink-3">{isSeller ? "Buyer" : "Seller"}</span>
                <span className="block font-semibold">{other?.full_name}</span>
                <span className="mt-0.5 block text-[13px] text-ink-3">
                  {other?.city}{!isSeller && t.seller?.total_ratings ? ` · ${Number(t.seller.seller_rating).toFixed(1)} from ${t.seller.total_ratings} ratings` : ""}
                </span>
              </span>
            </Link>
            <div className="rounded-[20px] bg-surface px-6 py-5 text-sm leading-relaxed text-ink-2">
              <strong className="mb-1 block text-ink">Contact and meeting up</strong>
              Use the message above to agree on a time and place. For pickups, choose a busy, well-lit public spot and check the item before you pay.
            </div>
          </aside>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col bg-white font-sans text-ink">
      <Navbar />
      <main className="flex-1">{body}</main>
      <Footer />
    </div>
  );
}

function Message({ title, text, action }) {
  return (
    <div className="mx-auto max-w-[480px] px-5 py-24 text-center">
      <h1 className="font-display text-3xl font-extrabold tracking-[-0.03em]">{title}</h1>
      <p className="mt-3 text-ink-2">{text}</p>
      <div className="mt-6 flex justify-center gap-3">
        {action}
        <Link to="/dashboard" className="inline-flex h-11 items-center rounded-full border border-line-strong px-6 text-sm font-semibold text-ink hover:text-ink">My bids</Link>
      </div>
    </div>
  );
}
