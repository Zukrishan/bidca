/** Dashboard - buyer "My bids": stats, tabs (active / won / lost / snipes / offers). Implements Dashboard.dc.html. */
import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { Gavel, Trophy, Timer, Tag } from "lucide-react";
import { API, useAuth, formatCAD, formatApiErrorDetail } from "../App";
import AppShell from "../components/layout/AppShell";
import Countdown from "../components/bidca/Countdown";
import StatusPill from "../components/bidca/StatusPill";
import EmptyState from "../components/bidca/EmptyState";
import Spinner from "../components/bidca/Spinner";
import { RatingMark } from "../components/bidca/Reputation";
import { formatDate } from "../lib/format";
import { exchangeLabel } from "../components/bidca/ExchangeMethods";

const TABS = [
  ["active", "Active"],
  ["won", "Won"],
  ["lost", "Lost"],
  ["snipes", "Snipes"],
  ["offers", "Offers"],
  ["history", "History"],
];
const OUTCOME = { completed: "positive", disputed: "neutral", failed: "negative" };

const mono = "font-mono tabular-nums";
const pill = "inline-flex h-[42px] items-center justify-center rounded-[10px] px-4 text-sm font-semibold";

function Thumb({ listing, size = 88 }) {
  const src = listing?.images?.[0];
  return (
    <div style={{ width: size, height: size }} className="flex-none overflow-hidden rounded-xl bg-wash">
      {src && <img src={src} alt="" className="h-full w-full object-cover" />}
    </div>
  );
}

function Stat({ label, value, sub, tone }) {
  return (
    <div className="border-b border-line p-5 sm:border-r sm:px-6 sm:py-[22px] [&:nth-child(2n)]:border-r-0 lg:[&:nth-child(2n)]:border-r lg:last:border-r-0">
      <div className="text-[13px] text-ink-3">{label}</div>
      <div className={`mt-1.5 ${mono} text-[28px] font-semibold sm:text-[30px] ${tone || "text-ink"}`}>{value}</div>
      <div className="mt-1 text-[13px] text-ink-2">{sub}</div>
    </div>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const [tab, setTab] = useState("active");
  const [state, setState] = useState({ loading: true, error: false, bids: [], snipes: [], offers: [], purchases: [], sales: [] });
  const [busy, setBusy] = useState(null);

  const load = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: false }));
    try {
      const [b, s, o, p, sl] = await Promise.all([
        axios.get(`${API}/users/me/bids`),
        axios.get(`${API}/users/me/snipes`),
        axios.get(`${API}/users/me/offers`),
        axios.get(`${API}/users/me/purchases`),
        axios.get(`${API}/users/me/sales`).catch(() => ({ data: {} })),
      ]);
      setState({
        loading: false,
        error: false,
        bids: b.data.bids || [],
        snipes: s.data.snipes || [],
        offers: o.data.offers || [],
        purchases: p.data.purchases || [],
        sales: sl.data.sales || [],
      });
    } catch (e) {
      setState((s) => ({ ...s, loading: false, error: true }));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const { bids, snipes, offers, purchases, sales } = state;
  const isLive = (l) => l && l.status === "active" && (!l.end_time || new Date(l.end_time) > new Date());
  const active = useMemo(() => bids.filter((b) => isLive(b)), [bids]);
  const lost = useMemo(() => bids.filter((b) => !isLive(b) && !b.is_winning), [bids]);
  const pendingSnipes = snipes.filter((s) => s.status === "pending");
  const winningCount = active.filter((b) => b.is_winning).length;
  const committed = active.filter((b) => b.is_winning).reduce((sum, b) => sum + (b.current_bid || 0), 0);
  const awaiting = purchases.filter((p) => !p.delivery_method).length;
  const wonTotal = purchases.reduce((sum, p) => sum + (p.amount || 0), 0);
  // Private ledger across both roles, newest first
  const history = useMemo(() => [
    ...purchases.map((p) => ({ ...p, role: "buyer" })),
    ...sales.map((p) => ({ ...p, role: "seller" })),
  ].sort((a, b) => new Date(b.created_at) - new Date(a.created_at)), [purchases, sales]);
  const counts = { active: active.length, won: purchases.length, lost: lost.length, snipes: pendingSnipes.length, offers: offers.length, history: history.length };

  const cancelSnipe = async (id) => {
    setBusy(id);
    try {
      await axios.delete(`${API}/sniper-bids/${id}`);
      toast.success("Snipe cancelled");
      setState((s) => ({ ...s, snipes: s.snipes.filter((x) => x._id !== id) }));
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not cancel the snipe");
    } finally {
      setBusy(null);
    }
  };

  const respond = async (id, action) => {
    setBusy(id);
    try {
      await axios.put(`${API}/offers/${id}/counter-response`, { action });
      toast.success(action === "accept" ? "Counter offer accepted" : "Counter offer declined");
      await load();
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not send your response");
    } finally {
      setBusy(null);
    }
  };

  const firstName = (user?.full_name || "").split(" ")[0];
  const hour = new Date().getHours();
  const greeting = `${hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening"}${firstName ? `, ${firstName}` : ""}`;

  const findMore = (
    <Link to="/auctions" className="inline-flex h-11 items-center rounded-full border border-line-strong px-5 text-[15px] font-semibold text-ink hover:border-ink hover:text-ink">
      Find more auctions
    </Link>
  );

  const bidRow = (b) => {
    const winning = b.is_winning;
    const live = isLive(b);
    return (
      <li key={b._id} className="grid grid-cols-[88px_minmax(0,1fr)] items-center gap-x-4 gap-y-3 border-b border-line py-[18px] md:grid-cols-[88px_minmax(0,1fr)_110px_110px_120px_140px] md:gap-5" data-testid="bid-row">
        <Thumb listing={b} />
        <div className="min-w-0">
          <Link to={`/auctions/${b._id}`} className="font-semibold leading-snug text-ink hover:text-red">{b.title}</Link>
          <div className="mt-1.5 text-[13px] text-ink-3">{[b.seller_name, b.city, `${b.bid_count || 0} bids`].filter(Boolean).join(" · ")}</div>
        </div>
        <div className="col-span-2 grid grid-cols-3 gap-3 md:contents">
          <div>
            <div className="text-xs text-ink-3">Current</div>
            <div className={`${mono} mt-0.5 text-[17px] font-semibold`}>{formatCAD(b.current_bid)}</div>
          </div>
          <div>
            <div className="text-xs text-ink-3">Your max</div>
            <div className={`${mono} mt-0.5 text-[17px]`}>{b.my_max_bid != null ? formatCAD(b.my_max_bid) : "-"}</div>
          </div>
          <div>
            {live ? <StatusPill status={winning ? "winning" : "outbid"} /> : <StatusPill status={winning ? "sold" : "ended"} label={winning ? "Won" : "Ended"} />}
            {live && <div className="mt-1.5 text-xs"><Countdown endTime={b.end_time} /></div>}
          </div>
        </div>
        <div className="col-span-2 md:col-span-1">
          {live ? (
            <Link
              to={`/auctions/${b._id}`}
              className={`${pill} w-full ${winning ? "border border-line-strong bg-white text-ink hover:border-ink hover:text-ink" : "bg-red text-white hover:bg-red-text hover:text-white"}`}
            >
              {winning ? "Raise max" : "Bid again"}
            </Link>
          ) : (
            <Link to={`/auctions/${b._id}`} className={`${pill} w-full border border-line-strong text-ink hover:text-ink`}>View</Link>
          )}
        </div>
      </li>
    );
  };

  const smallRow = (key, listing, body, right) => (
    <li key={key} className="flex flex-wrap items-center gap-4 border-b border-line py-4">
      <Thumb listing={listing} size={56} />
      <div className="min-w-0 flex-1 basis-48">
        <Link to={`/auctions/${listing?._id}`} className="font-semibold text-ink hover:text-red">{listing?.title}</Link>
        <div className="mt-0.5 text-[13px] text-ink-3">{body}</div>
      </div>
      {right}
    </li>
  );

  let content;
  if (state.loading) content = <div className="flex justify-center py-20"><Spinner size={28} /></div>;
  else if (state.error)
    content = (
      <div className="rounded-2xl border border-line p-10 text-center" role="alert">
        <p className="text-ink-2">We could not load your bids.</p>
        <button type="button" onClick={load} className="mt-4 h-11 rounded-full bg-ink px-6 text-sm font-semibold text-white">Try again</button>
      </div>
    );
  else if (tab === "active")
    content = active.length ? <ul className="m-0 list-none p-0">{active.map(bidRow)}</ul> : (
      <EmptyState icon={Gavel} title="No active bids" description="Bid on an auction and it will show up here with a live countdown." action={findMore} />
    );
  else if (tab === "lost")
    content = lost.length ? <ul className="m-0 list-none p-0">{lost.map(bidRow)}</ul> : (
      <EmptyState icon={Gavel} title="No lost auctions" description="Auctions you bid on but did not win will appear here." />
    );
  else if (tab === "won")
    content = purchases.length ? (
      <ul className="m-0 list-none p-0">
        {purchases.map((p) =>
          smallRow(
            p._id,
            p.listing,
            <>Won for <span className={`${mono} text-ink`}>{formatCAD(p.amount)}</span>{p.created_at ? ` · ${formatDate(p.created_at)}` : ""} · {p.delivery_method ? `${exchangeLabel(p.delivery_method)} chosen` : "Exchange not arranged yet"}</>,
            <Link to={`/purchases/${p._id}`} className={`${pill} ${p.delivery_method ? "border border-line-strong text-ink hover:text-ink" : "bg-red text-white hover:bg-red-text hover:text-white"}`}>
              {p.delivery_method ? "View order" : "Arrange exchange"}
            </Link>
          )
        )}
      </ul>
    ) : <EmptyState icon={Trophy} title="Nothing won yet" description="Items you win will be listed here with the next steps." action={findMore} />;
  else if (tab === "history")
    content = history.length ? (
      <ul className="m-0 list-none p-0" data-testid="history-list">
        {history.map((t) =>
          smallRow(
            `${t.role}-${t._id}`,
            t.listing,
            <>
              <span className="font-semibold text-ink">{t.role === "seller" ? "Sold" : "Bought"}</span> for <span className={`${mono} text-ink`}>{formatCAD(t.amount)}</span>
              {t.created_at ? ` · ${formatDate(t.created_at)}` : ""}
              {t.role === "seller" && t.buyer_name ? ` · to ${t.buyer_name}` : ""}
            </>,
            <div className="flex flex-wrap items-center gap-3">
              {OUTCOME[t.status] ? <RatingMark rating={OUTCOME[t.status]} /> : <StatusPill status="pending" label="Awaiting ratings" />}
              <Link to={`/purchases/${t._id}`} className={`${pill} border border-line-strong text-ink hover:text-ink`}>View</Link>
            </div>
          )
        )}
      </ul>
    ) : <EmptyState icon={Trophy} title="No exchanges yet" description="Things you buy or sell will be listed here, with how each one turned out." />;
  else if (tab === "snipes")
    content = snipes.length ? (
      <ul className="m-0 list-none p-0">
        {snipes.map((s) =>
          smallRow(
            s._id,
            s.listing,
            <>Snipe at <span className={`${mono} text-ink`}>{formatCAD(s.max_bid)}</span> · {s.status === "pending" ? <>closes <Countdown endTime={s.listing?.end_time} className="text-[13px]" /></> : <StatusPill status={s.status} className="align-middle" />}</>,
            s.status === "pending" ? (
              <button type="button" disabled={busy === s._id} onClick={() => cancelSnipe(s._id)} className="text-sm font-semibold underline hover:text-red disabled:opacity-50">Cancel</button>
            ) : null
          )
        )}
      </ul>
    ) : <EmptyState icon={Timer} title="No scheduled snipes" description="Set a snipe on an auction to place your bid in the last moments." />;
  else
    content = offers.length ? (
      <ul className="m-0 list-none p-0">
        {offers.map((o) => {
          const countered = o.status === "countered";
          return smallRow(
            o._id,
            o.listing,
            <>
              You offered <span className={`${mono} text-ink`}>{formatCAD(o.amount)}</span>
              {countered && <> · seller countered <span className={`${mono} text-ink`}>{formatCAD(o.counter_amount)}</span></>}
              {!countered && <> · <StatusPill status={o.status} className="align-middle" /></>}
            </>,
            countered ? (
              <div className="flex gap-2">
                <button type="button" disabled={busy === o._id} onClick={() => respond(o._id, "accept")} className="h-[38px] rounded-[10px] bg-ink px-4 text-[13px] font-semibold text-white disabled:opacity-50">Accept counter</button>
                <button type="button" disabled={busy === o._id} onClick={() => respond(o._id, "decline")} className="h-[38px] rounded-[10px] border border-line-strong px-4 text-[13px] font-semibold text-ink disabled:opacity-50">Decline</button>
              </div>
            ) : null
          );
        })}
      </ul>
    ) : <EmptyState icon={Tag} title="No offers yet" description="Offers you make on Best Offer listings will appear here." />;

  return (
    <AppShell title="My bids" subtitle={greeting} actions={findMore} badges={{ "/notifications": null }}>
      <div className="grid grid-cols-2 overflow-hidden rounded-[18px] border border-line lg:grid-cols-4" data-testid="dash-stats">
        <Stat label="Active bids" value={active.length} sub={`${winningCount} winning · ${active.length - winningCount} outbid`} />
        <Stat label="Committed" value={formatCAD(committed)} sub="Current bids you lead" />
        <Stat label="Won, awaiting exchange" value={awaiting} sub="Agree how to exchange" tone={awaiting ? "text-red-text" : undefined} />
        <Stat label="Won in total" value={formatCAD(wonTotal)} sub={`${purchases.length} item${purchases.length === 1 ? "" : "s"}`} />
      </div>

      <div role="tablist" aria-label="Bid status" className="no-scrollbar mt-9 flex gap-7 overflow-x-auto border-b border-line text-[15px]">
        {TABS.map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className={`-mb-px flex-none whitespace-nowrap border-b-2 pb-3.5 ${tab === key ? "border-ink font-semibold text-ink" : "border-transparent font-medium text-ink-3 hover:text-ink"}`}
          >
            {label} <span className="font-mono text-xs text-ink-3">{counts[key]}</span>
          </button>
        ))}
      </div>
      <div className="mt-2">{content}</div>
    </AppShell>
  );
}
