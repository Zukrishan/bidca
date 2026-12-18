/** Notifications - grouped feed (Today / Yesterday / Earlier). Implements Notifications.dc.html. */
import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { Bell, Gavel, ArrowDown, Trophy, Tag, CheckCircle2, Clock, Truck, ShieldCheck, PackageX } from "lucide-react";
import { API, formatApiErrorDetail } from "../App";
import AppShell from "../components/layout/AppShell";
import EmptyState from "../components/bidca/EmptyState";
import Spinner from "../components/bidca/Spinner";
import { formatRelative, formatDate } from "../lib/format";

const PAGE = 30;

const TYPES = {
  outbid: [ArrowDown, "red"],
  new_bid: [Gavel, "ink"],
  auction_won: [Trophy, "green"],
  item_sold: [Trophy, "green"],
  item_unsold: [PackageX, "ink"],
  new_offer: [Tag, "ink"],
  counter_offer: [Tag, "ink"],
  offer_accepted: [CheckCircle2, "green"],
  offer_declined: [Tag, "red"],
  ending_soon: [Clock, "red"],
  delivery_chosen: [Truck, "ink"],
  verification: [ShieldCheck, "green"],
  listing_status: [CheckCircle2, "green"],
};
const TONE = { red: "bg-bad-bg text-bad-fg", green: "bg-ok-bg text-ok-fg", ink: "bg-wash text-ink" };

function dayKey(iso) {
  const d = new Date(iso);
  const start = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const diff = Math.round((start(new Date()) - start(d)) / 86400000);
  return diff <= 0 ? "Today" : diff === 1 ? "Yesterday" : "Earlier";
}

export default function Notifications() {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);
  const [more, setMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState(false);

  const fetchPage = useCallback(async (skip) => {
    const { data } = await axios.get(`${API}/notifications`, { params: { limit: PAGE, skip } });
    return data;
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(false);
    try {
      const data = await fetchPage(0);
      setItems(data.notifications || []);
      setUnread(data.unread_count || 0);
      setHasMore((data.notifications || []).length >= PAGE);
    } catch (e) {
      setError(true);
    } finally {
      setLoading(false);
    }
  }, [fetchPage]);

  useEffect(() => {
    load();
  }, [load]);

  const loadMore = async () => {
    setMore(true);
    try {
      const data = await fetchPage(items.length);
      const next = data.notifications || [];
      setItems((cur) => {
        const seen = new Set(cur.map((n) => n._id));
        return [...cur, ...next.filter((n) => !seen.has(n._id))];
      });
      setHasMore(next.length >= PAGE);
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not load more");
    } finally {
      setMore(false);
    }
  };

  const open = async (n) => {
    if (!n.read) {
      setItems((cur) => cur.map((x) => (x._id === n._id ? { ...x, read: true } : x)));
      setUnread((u) => Math.max(0, u - 1));
      axios.put(`${API}/notifications/${n._id}/read`).catch(() => {});
    }
    if (n.listing_id) navigate(`/auctions/${n.listing_id}`);
  };

  const markAll = async () => {
    try {
      await axios.put(`${API}/notifications/read-all`);
      setItems((cur) => cur.map((x) => ({ ...x, read: true })));
      setUnread(0);
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not mark all as read");
    }
  };

  const groups = useMemo(() => {
    const out = { Today: [], Yesterday: [], Earlier: [] };
    items.forEach((n) => out[dayKey(n.created_at)].push(n));
    return Object.entries(out).filter(([, list]) => list.length);
  }, [items]);

  const actions = (
    <button type="button" onClick={markAll} disabled={!unread} className="h-[42px] rounded-full border border-line-strong bg-white px-[18px] text-sm font-semibold text-ink hover:border-ink disabled:cursor-not-allowed disabled:text-ink-3 disabled:hover:border-line-strong">
      Mark all as read
    </button>
  );

  return (
    <AppShell title="Notifications" subtitle={unread ? `${unread} unread` : null} actions={actions} badges={{ "/notifications": unread || null }}>
      <div className="max-w-[980px]">
        {loading ? (
          <div className="flex justify-center py-20"><Spinner size={28} /></div>
        ) : error ? (
          <div className="rounded-2xl border border-line p-10 text-center" role="alert">
            <p className="text-ink-2">We could not load your notifications.</p>
            <button type="button" onClick={load} className="mt-4 h-11 rounded-full bg-ink px-6 text-sm font-semibold text-white">Try again</button>
          </div>
        ) : items.length === 0 ? (
          <EmptyState icon={Bell} title="You're all caught up" description="Bids, offers, wins and account updates will show up here." />
        ) : (
          <>
            {groups.map(([day, list]) => (
              <section key={day} aria-label={day}>
                <h2 className="mb-1.5 mt-8 text-xs font-semibold uppercase tracking-[0.14em] text-ink-3 first:mt-0">{day}</h2>
                <ul className="m-0 list-none p-0">
                  {list.map((n) => {
                    const [Icon, tone] = TYPES[n.type] || [Bell, "ink"];
                    return (
                      <li key={n._id}>
                        <button
                          type="button"
                          onClick={() => open(n)}
                          className={`-mx-3.5 flex w-[calc(100%+28px)] items-start gap-4 rounded-[14px] px-3.5 py-4 text-left hover:bg-surface ${n.read ? "" : "bg-surface"}`}
                        >
                          <span className={`flex h-10 w-10 flex-none items-center justify-center rounded-full ${TONE[tone]}`}>
                            <Icon size={18} strokeWidth={1.9} aria-hidden="true" />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className={`block text-[15px] leading-snug text-ink ${n.read ? "" : "font-semibold"}`}>{n.message}</span>
                            <span className="mt-1 block text-[13px] text-ink-3" title={formatDate(n.created_at, { time: true })}>{formatRelative(n.created_at)}</span>
                          </span>
                          {!n.read && <span className="mt-2 h-[9px] w-[9px] flex-none rounded-full bg-red"><span className="sr-only">Unread</span></span>}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))}
            {hasMore && (
              <div className="mt-8 flex justify-center">
                <button type="button" onClick={loadMore} disabled={more} className="h-11 rounded-full border border-line-strong px-6 text-sm font-semibold text-ink hover:border-ink disabled:opacity-60">
                  {more ? "Loading..." : "Load more"}
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
