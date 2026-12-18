import React, { useState, useEffect, useCallback, useMemo } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { Plus, ImageOff, ShieldAlert, X } from "lucide-react";
import { API, useAuth, formatApiErrorDetail, formatCAD } from "../App";
import AppShell from "../components/layout/AppShell";
import Countdown from "../components/bidca/Countdown";
import StatusPill from "../components/bidca/StatusPill";
import EmptyState from "../components/bidca/EmptyState";
import Spinner from "../components/bidca/Spinner";
import { maskName, formatDate } from "../lib/format";

const TABS = [
  { key: "all", label: "All" },
  { key: "draft", label: "Drafts" },
  { key: "active", label: "Live" },
  { key: "pending", label: "In review" },
  { key: "sold", label: "Sold" },
  { key: "unsold", label: "Unsold" },
];

const inTab = (l, tab) => {
  if (tab === "all") return l.status !== "draft"; // drafts live in their own tab
  if (tab === "unsold") return l.status === "unsold" || l.status === "ended";
  return l.status === tab;
};

const btnOutline =
  "inline-flex h-9 items-center justify-center rounded-[10px] border border-line-strong bg-white px-3.5 text-sm font-semibold text-ink hover:border-ink disabled:opacity-50";

function Thumb({ src, size = 52 }) {
  return (
    <div className="flex-none overflow-hidden rounded-[10px] bg-wash" style={{ width: size, height: size }}>
      {src ? (
        <img src={src} alt="" className="h-full w-full object-cover" />
      ) : (
        <div className="flex h-full w-full items-center justify-center text-ink-3"><ImageOff size={18} strokeWidth={1.75} /></div>
      )}
    </div>
  );
}

function ConfirmDialog({ title, body, confirmLabel, danger, busy, onConfirm, onCancel, children }) {
  useEffect(() => {
    const h = (e) => e.key === "Escape" && onCancel();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onCancel]);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4" onClick={onCancel}>
      <div role="dialog" aria-modal="true" aria-label={title} onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between gap-4">
          <h2 className="m-0 font-display text-xl font-bold tracking-[-0.02em]">{title}</h2>
          <button type="button" onClick={onCancel} aria-label="Close" className="text-ink-3 hover:text-ink"><X size={20} /></button>
        </div>
        {body && <p className="mt-2 text-[15px] leading-relaxed text-ink-2">{body}</p>}
        {children}
        <div className="mt-6 flex justify-end gap-3">
          <button type="button" onClick={onCancel} className={btnOutline}>Cancel</button>
          <button type="button" onClick={onConfirm} disabled={busy}
            className={`inline-flex h-9 items-center rounded-[10px] px-4 text-sm font-semibold text-white disabled:opacity-50 ${danger ? "bg-bad-fg" : "bg-ink"}`}>
            {busy ? "Working..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function SellerDashboard() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [offers, setOffers] = useState([]);
  const [listings, setListings] = useState([]);
  const [sales, setSales] = useState([]);
  const [quota, setQuota] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("all");
  const [dialog, setDialog] = useState(null); // {type: end|counter, listing|offer}
  const [counter, setCounter] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError("");
    try {
      const [s, o, l, sl, qt] = await Promise.all([
        axios.get(`${API}/users/me/seller-stats`),
        axios.get(`${API}/users/me/offers/incoming`).catch(() => ({ data: { offers: [] } })),
        axios.get(`${API}/users/me/listings`),
        axios.get(`${API}/users/me/sales`).catch(() => ({ data: { sales: [] } })),
        axios.get(`${API}/listings/me/quota`).catch(() => ({ data: null })),
      ]);
      setQuota(qt.data);
      setStats(s.data);
      setOffers(o.data.offers || []);
      setListings(l.data.listings || []);
      setSales(sl.data.sales || []);
    } catch (e) {
      setError(formatApiErrorDetail(e.response?.data?.detail) || "Could not load your dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const counts = useMemo(() => {
    const c = {};
    TABS.forEach((t) => { c[t.key] = listings.filter((l) => inTab(l, t.key)).length; });
    return c;
  }, [listings]);
  const shown = listings.filter((l) => inTab(l, tab));
  const verified = user?.verification_badge || user?.verification_status === "verified";
  const liveValue = listings.filter((l) => l.status === "active").reduce((a, l) => a + (Number(l.current_bid) || 0), 0);
  const liveBids = listings.filter((l) => l.status === "active").reduce((a, l) => a + (l.bid_count || 0), 0);

  const act = async (fn, okMsg) => {
    setBusy(true);
    try {
      await fn();
      if (okMsg) toast.success(okMsg);
      setDialog(null);
      await load();
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Something went wrong");
    } finally {
      setBusy(false);
    }
  };

  const respond = (offer, action, amount) =>
    act(() => {
      const params = new URLSearchParams({ action });
      if (amount) params.set("counter_amount", String(amount));
      return axios.put(`${API}/offers/${offer._id}/respond?${params.toString()}`);
    }, action === "accept" ? "Offer accepted" : action === "decline" ? "Offer declined" : "Counter offer sent");

  const stat = (k, v, sub, red) => (
    <div className="border-b border-line p-5 sm:border-r sm:px-6 sm:py-[22px] [&:nth-child(2n)]:border-r-0 lg:[&:nth-child(2n)]:border-r lg:[&:last-child]:border-r-0 lg:border-b-0">
      <div className="text-[13px] text-ink-3">{k}</div>
      <div className={`mt-1.5 font-mono text-[28px] font-semibold tabular-nums ${red ? "text-red-text" : "text-ink"}`}>{v}</div>
      <div className="mt-1 text-[13px] text-ink-2">{sub}</div>
    </div>
  );

  const rowActions = (l) => {
    if (l.status === "draft") {
      return (
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm font-semibold">
          <Link to={`/listings/${l._id}/edit`} className="underline" data-testid={`continue-${l._id}`}>Continue editing</Link>
          <button type="button" onClick={() => setDialog({ type: "delete", listing: l })} className="text-bad-fg underline" data-testid={`delete-${l._id}`}>Delete</button>
        </div>
      );
    }
    const canEdit = ["pending", "active", "rejected"].includes(l.status);
    const canEnd = l.status === "active" && !(l.bid_count > 0);
    const canRelist = l.status === "unsold" || l.status === "ended";
    return (
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm font-semibold">
        <Link to={`/auctions/${l._id}`} className="underline">View</Link>
        {canEdit && <Link to={`/listings/${l._id}/edit`} className="underline">Edit</Link>}
        {canEnd && <button type="button" onClick={() => setDialog({ type: "end", listing: l })} className="text-bad-fg underline">End early</button>}
        {canRelist && (
          <button type="button" disabled={busy}
            onClick={() => act(() => axios.post(`${API}/listings/${l._id}/relist`), "Relisted. It will go back through review.")}
            className="underline">Relist</button>
        )}
      </div>
    );
  };

  const priceOf = (l) => (l.listing_type === "fixed_price" ? l.buy_it_now_price : l.current_bid);
  const noteOf = (l) => {
    const bits = [];
    if (l.buy_it_now_price && l.listing_type !== "fixed_price") bits.push(`Buy It Now ${formatCAD(l.buy_it_now_price)}`);
    if (l.listing_type === "fixed_price") bits.push("Buy It Now");
    if (l.reserve_price && !l.reserve_met && l.status === "active") bits.push("Reserve not met");
    if (l.status === "rejected") bits.push("Rejected by review. Edit to resubmit.");
    if (l.status === "pending") bits.push("Waiting for admin review");
    if (l.status === "draft") bits.push("Not submitted yet. Only you can see it.");
    if (l.duplicate_of && ["pending", "active"].includes(l.status)) bits.push("Looks like another of your listings");
    return bits.join(" · ");
  };

  const endsCell = (l) =>
    l.status === "active" ? <Countdown endTime={l.end_time} /> : <span className="font-mono text-ink-3">{l.status === "pending" || l.status === "draft" ? "-" : "Ended"}</span>;

  return (
    <AppShell
      title="Listings & offers"
      subtitle="Seller dashboard"
      actions={
        <Link to="/create-listing" data-testid="new-listing-btn"
          className="inline-flex items-center gap-2 rounded-full bg-red px-[22px] py-3 font-semibold text-white hover:bg-red-text">
          <Plus size={18} aria-hidden="true" /> Sell an item
        </Link>
      }
    >
      {loading ? (
        <div className="flex justify-center py-24"><Spinner size={28} /></div>
      ) : error ? (
        <div className="rounded-2xl border border-line p-8 text-center">
          <p className="text-bad-fg">{error}</p>
          <button type="button" onClick={() => { setLoading(true); load(); }} className={`${btnOutline} mt-4`}>Try again</button>
        </div>
      ) : (
        <div data-testid="seller-dashboard-title">
          {!verified && (
            <div className="mb-6 flex items-start gap-3 rounded-2xl bg-warn-bg p-4 text-sm leading-relaxed text-warn-fg">
              <ShieldAlert size={20} className="mt-0.5 flex-none" aria-hidden="true" />
              <div>
                <strong>ID verification is required to sell.</strong> Verify your ID so your listings can go live.{" "}
                <Link to="/verification" className="font-semibold underline">Verify now</Link>
              </div>
            </div>
          )}

          {quota && !quota.exempt && (
            <p className={`mb-4 mt-0 text-sm ${quota.remaining === 0 ? "font-semibold text-bad-fg" : "text-ink-2"}`} data-testid="quota-text" role="status">
              {quota.used} of {quota.limit} listings used this month
              {quota.remaining === 0 ? `. You can list again on ${quota.resets_on}.` : ""}
            </p>
          )}
          <div className="grid grid-cols-2 overflow-hidden rounded-[18px] border border-line lg:grid-cols-4">
            {stat("Live listings", stats?.active_listings ?? 0, `${liveBids} bids across them`)}
            {stat("Current value", formatCAD(liveValue), "Sum of leading bids")}
            {stat("Offers to answer", offers.length, offers.length ? "Offers expire after 48 hours" : "Nothing waiting", offers.length > 0)}
            {stat("Total sales", formatCAD(stats?.total_revenue ?? 0), `${stats?.total_sales ?? 0} items · ${Math.round(stats?.positive_percentage ?? 100)}% positive`)}
          </div>

          {offers.length > 0 && (
            <section className="mt-9 rounded-[18px] border border-ink p-5 sm:p-6" aria-label="Offers waiting on you">
              <div className="flex items-baseline justify-between gap-4">
                <h2 className="m-0 font-display text-[22px] font-bold">
                  Offers waiting on you <span className="ml-1.5 font-mono text-[15px] text-red-text">{offers.length}</span>
                </h2>
              </div>
              {offers.map((o) => {
                const l = o.listing || {};
                const countered = o.status === "countered";
                return (
                  <div key={o._id} className="mt-[18px] grid grid-cols-[64px_minmax(0,1fr)] items-center gap-x-5 gap-y-3 border-t border-line pt-[18px] md:grid-cols-[64px_minmax(0,1fr)_140px_auto]">
                    <Thumb src={l.images?.[0]} size={64} />
                    <div className="min-w-0">
                      <Link to={`/auctions/${l._id}`} className="font-semibold">{l.title}</Link>
                      <div className="mt-1 text-[13px] text-ink-3">From {maskName(o.buyer_name)} · {formatDate(o.created_at)}</div>
                      {o.message && <div className="mt-2 text-sm italic text-ink-2">&ldquo;{o.message}&rdquo;</div>}
                    </div>
                    <div className="col-span-2 md:col-span-1">
                      <div className="text-xs text-ink-3">{countered ? "Your counter" : "Offer"}</div>
                      <div className="mt-0.5 font-mono text-[22px] font-semibold tabular-nums">{formatCAD(countered ? o.counter_amount : o.amount)}</div>
                      <div className="mt-0.5 text-xs text-ink-2">
                        {l.buy_it_now_price ? `Price ${formatCAD(l.buy_it_now_price)}` : `High bid ${formatCAD(l.current_bid)}`}
                      </div>
                    </div>
                    <div className="col-span-2 flex flex-wrap justify-end gap-2 md:col-span-1">
                      {countered ? (
                        <span className="text-sm text-ink-2">Waiting for the buyer</span>
                      ) : (
                        <>
                          <button type="button" disabled={busy} onClick={() => respond(o, "decline")} className={`${btnOutline} h-[42px]`}>Decline</button>
                          <button type="button" disabled={busy} onClick={() => { setCounter(""); setDialog({ type: "counter", offer: o }); }} className={`${btnOutline} h-[42px]`}>Counter</button>
                          <button type="button" disabled={busy} onClick={() => respond(o, "accept")} className="inline-flex h-[42px] items-center rounded-[10px] bg-ink px-4 text-sm font-semibold text-white disabled:opacity-50">Accept</button>
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </section>
          )}

          <div role="tablist" aria-label="Listing status" className="mt-10 flex gap-7 overflow-x-auto border-b border-line text-[15px]">
            {TABS.map((t) => (
              <button key={t.key} type="button" role="tab" aria-selected={tab === t.key} onClick={() => setTab(t.key)}
                data-testid={`filter-${t.key}`}
                className={`-mb-px flex-none whitespace-nowrap border-b-2 pb-3.5 ${tab === t.key ? "border-ink font-semibold text-ink" : "border-transparent font-medium text-ink-3 hover:text-ink"}`}>
                {t.label} <span className="font-mono text-xs text-ink-3">{counts[t.key]}</span>
              </button>
            ))}
          </div>

          {shown.length === 0 ? (
            <EmptyState className="mt-6" title={tab === "all" ? "No listings yet" : tab === "draft" ? "No drafts" : "Nothing here"}
              description={tab === "all" ? "List your first item and reach buyers across BC." : tab === "draft" ? "Use Save draft on the sell form to keep your work for later." : "No listings match this filter."}
              action={tab === "all" && <Link to="/create-listing" className="rounded-full bg-red px-5 py-2.5 font-semibold text-white hover:bg-red-text">Sell an item</Link>} />
          ) : (
            <>
              <table className="mt-1 hidden w-full border-collapse text-[15px] md:table">
                <thead>
                  <tr className="text-left text-xs uppercase tracking-[0.08em] text-ink-3">
                    <th scope="col" className="py-3.5 font-medium">Listing</th>
                    <th scope="col" className="py-3.5 font-medium">Status</th>
                    <th scope="col" className="py-3.5 text-right font-medium">Price</th>
                    <th scope="col" className="py-3.5 text-right font-medium">Bids</th>
                    <th scope="col" className="py-3.5 text-right font-medium">Watchers</th>
                    <th scope="col" className="py-3.5 text-right font-medium">Ends</th>
                    <th scope="col" className="py-3.5"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map((l) => (
                    <tr key={l._id} className="border-t border-line" data-testid={`listing-${l._id}`}>
                      <td className="py-3.5">
                        <div className="flex items-center gap-3.5">
                          <Thumb src={l.images?.[0]} />
                          <div className="min-w-0">
                            <Link to={`/auctions/${l._id}`} className="line-clamp-2 font-semibold">{l.title}</Link>
                            <div className="mt-0.5 text-xs text-ink-3">{noteOf(l)}</div>
                          </div>
                        </div>
                      </td>
                      <td className="py-3.5"><StatusPill status={l.status} /></td>
                      <td className="py-3.5 text-right font-mono font-semibold tabular-nums">{formatCAD(priceOf(l))}</td>
                      <td className="py-3.5 text-right font-mono tabular-nums">{l.bid_count || 0}</td>
                      <td className="py-3.5 text-right font-mono tabular-nums">{l.watchers_count || 0}</td>
                      <td className="py-3.5 text-right font-mono tabular-nums">{endsCell(l)}</td>
                      <td className="py-3.5 pl-5 text-right">{rowActions(l)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <ul className="m-0 mt-2 list-none space-y-3 p-0 md:hidden">
                {shown.map((l) => (
                  <li key={l._id} className="rounded-2xl border border-line p-4" data-testid={`listing-${l._id}`}>
                    <div className="flex gap-3">
                      <Thumb src={l.images?.[0]} size={64} />
                      <div className="min-w-0 flex-1">
                        <Link to={`/auctions/${l._id}`} className="line-clamp-2 font-semibold">{l.title}</Link>
                        <div className="mt-1"><StatusPill status={l.status} /></div>
                      </div>
                    </div>
                    <dl className="m-0 mt-3 grid grid-cols-4 gap-2 text-xs text-ink-3">
                      <div><dt>Price</dt><dd className="m-0 font-mono text-sm font-semibold text-ink">{formatCAD(priceOf(l))}</dd></div>
                      <div><dt>Bids</dt><dd className="m-0 font-mono text-sm text-ink">{l.bid_count || 0}</dd></div>
                      <div><dt>Watchers</dt><dd className="m-0 font-mono text-sm text-ink">{l.watchers_count || 0}</dd></div>
                      <div><dt>Ends</dt><dd className="m-0 font-mono text-sm">{endsCell(l)}</dd></div>
                    </dl>
                    {noteOf(l) && <div className="mt-2 text-xs text-ink-3">{noteOf(l)}</div>}
                    <div className="mt-3 border-t border-line pt-3">{rowActions(l)}</div>
                  </li>
                ))}
              </ul>
            </>
          )}

          <section className="mt-12" aria-label="Recent sales">
            <h2 className="m-0 mb-4 font-display text-[22px] font-bold tracking-[-0.02em]">Recent sales</h2>
            {sales.length === 0 ? (
              <p className="text-[15px] text-ink-3">No sales yet. Sold items will show up here.</p>
            ) : (
              <ul className="m-0 list-none divide-y divide-line rounded-2xl border border-line p-0">
                {sales.slice(0, 8).map((s) => (
                  <li key={s._id}>
                    <Link to={`/purchases/${s._id}`} className="flex items-center gap-4 p-4 hover:bg-surface">
                      <Thumb src={s.listing?.images?.[0]} size={48} />
                      <div className="min-w-0 flex-1">
                        <div className="truncate font-semibold">{s.listing?.title || "Listing removed"}</div>
                        <div className="text-xs text-ink-3">
                          {s.buyer_name ? `Sold to ${maskName(s.buyer_name)} · ` : ""}{formatDate(s.created_at)}
                        </div>
                      </div>
                      <div className="font-mono font-semibold tabular-nums">{formatCAD(s.amount)}</div>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}

      {dialog?.type === "end" && (
        <ConfirmDialog title="End this listing early?" danger busy={busy} confirmLabel="End listing"
          body={`"${dialog.listing.title}" will close now and be marked unsold. This can't be undone, but you can relist it afterwards.`}
          onCancel={() => setDialog(null)}
          onConfirm={() => act(() => axios.post(`${API}/listings/${dialog.listing._id}/end`), "Listing ended")} />
      )}
      {dialog?.type === "delete" && (
        <ConfirmDialog title="Delete this draft?" danger busy={busy} confirmLabel="Delete draft"
          body={`"${dialog.listing.title}" will be deleted. This can't be undone.`}
          onCancel={() => setDialog(null)}
          onConfirm={() => act(() => axios.delete(`${API}/listings/${dialog.listing._id}`), "Draft deleted")} />
      )}
      {dialog?.type === "counter" && (
        <ConfirmDialog title="Counter this offer" busy={busy} confirmLabel="Send counter"
          body={`They offered ${formatCAD(dialog.offer.amount)}. Enter the amount you would accept.`}
          onCancel={() => setDialog(null)}
          onConfirm={() => {
            const n = parseFloat(counter);
            if (!n || n <= 0) { toast.error("Enter a valid amount"); return; }
            respond(dialog.offer, "counter", n);
          }}>
          <label className="mt-4 block text-sm font-semibold" htmlFor="counter-amount">Counter amount (CAD)</label>
          <input id="counter-amount" type="number" min="1" step="0.01" autoFocus value={counter}
            onChange={(e) => setCounter(e.target.value)}
            className="mt-1.5 h-12 w-full rounded-[10px] border border-line-strong px-3.5 font-mono outline-none focus:border-ink focus:ring-1 focus:ring-ink" />
        </ConfirmDialog>
      )}
    </AppShell>
  );
}
