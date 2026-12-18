/** Watchlist - watched listings grid + saved searches. Implements Watchlist.dc.html. */
import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { Heart, Search } from "lucide-react";
import { API, formatCAD, formatApiErrorDetail } from "../App";
import AppShell from "../components/layout/AppShell";
import Countdown from "../components/bidca/Countdown";
import EmptyState from "../components/bidca/EmptyState";
import Spinner from "../components/bidca/Spinner";

function searchHref(s) {
  const p = new URLSearchParams();
  if (s.query) p.set("q", s.query);
  if (s.category) p.set("category", s.category);
  if (s.min_price != null) p.set("min_price", s.min_price);
  if (s.max_price != null) p.set("max_price", s.max_price);
  const qs = p.toString();
  return `/auctions${qs ? `?${qs}` : ""}`;
}

function searchFilters(s) {
  const parts = [];
  if (s.category) parts.push(s.category);
  if (s.min_price != null || s.max_price != null)
    parts.push(`${s.min_price != null ? formatCAD(s.min_price) : "Any"} - ${s.max_price != null ? formatCAD(s.max_price) : "Any"}`);
  return parts.join(" · ") || "All categories";
}

export default function Watchlist() {
  const [items, setItems] = useState([]);
  const [searches, setSearches] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [sort, setSort] = useState("ending");

  const load = useCallback(async () => {
    setLoading(true);
    setError(false);
    try {
      const [w, s] = await Promise.all([axios.get(`${API}/users/me/watchlist`), axios.get(`${API}/saved-searches`)]);
      setItems(w.data.watchlist || []);
      setSearches(s.data.saved_searches || []);
    } catch (e) {
      setError(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const remove = async (id) => {
    try {
      await axios.post(`${API}/listings/${id}/watch`);
      setItems((list) => list.filter((l) => l._id !== id));
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not update your watchlist");
    }
  };

  const delSearch = async (id) => {
    try {
      await axios.delete(`${API}/saved-searches/${id}`);
      setSearches((list) => list.filter((s) => s._id !== id));
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not delete the search");
    }
  };

  const sorted = useMemo(() => {
    if (sort === "recent") return items;
    const t = (l) => (l.end_time ? new Date(l.end_time).getTime() : Infinity);
    const ended = (l) => l.status !== "active" || t(l) < Date.now();
    return [...items].sort((a, b) => Number(ended(a)) - Number(ended(b)) || t(a) - t(b));
  }, [items, sort]);

  const sortControl = (
    <label className="flex items-center gap-2 text-sm text-ink-2">
      Sort
      <select value={sort} onChange={(e) => setSort(e.target.value)} className="h-[42px] rounded-full border border-line-strong bg-white px-3 text-sm font-semibold text-ink">
        <option value="ending">Ending soonest</option>
        <option value="recent">Recently added</option>
      </select>
    </label>
  );

  return (
    <AppShell title="Watchlist" actions={items.length > 1 ? sortControl : null}>
      {loading ? (
        <div className="flex justify-center py-20"><Spinner size={28} /></div>
      ) : error ? (
        <div className="rounded-2xl border border-line p-10 text-center" role="alert">
          <p className="text-ink-2">We could not load your watchlist.</p>
          <button type="button" onClick={load} className="mt-4 h-11 rounded-full bg-ink px-6 text-sm font-semibold text-white">Try again</button>
        </div>
      ) : (
        <>
          {sorted.length === 0 ? (
            <EmptyState
              icon={Heart}
              title="Your watchlist is empty"
              description="Tap the heart on any listing to keep an eye on it."
              action={<Link to="/auctions" className="inline-flex h-11 items-center rounded-full bg-red px-6 font-semibold text-white hover:bg-red-text hover:text-white">Browse auctions</Link>}
            />
          ) : (
            <div className="grid grid-cols-2 gap-x-4 gap-y-8 sm:gap-x-5 md:grid-cols-3 xl:grid-cols-4" data-testid="watchlist-grid">
              {sorted.map((l) => {
                const over = l.status !== "active" || (l.end_time && new Date(l.end_time) < new Date());
                return (
                  <div key={l._id}>
                    <Link to={`/auctions/${l._id}`} className="relative block aspect-square overflow-hidden rounded-[14px] bg-wash">
                      {l.images?.[0] && <img src={l.images[0]} alt={l.title} className={`h-full w-full object-cover ${over ? "opacity-55" : ""}`} />}
                      {over && <span className="absolute left-2.5 top-2.5 rounded-full bg-ink px-2.5 py-1 text-xs font-semibold text-white">Ended</span>}
                    </Link>
                    <div className="mt-3 flex items-start justify-between gap-2.5">
                      <Link to={`/auctions/${l._id}`} className="text-[15px] font-semibold leading-snug text-ink hover:text-red">{l.title}</Link>
                      <button type="button" aria-label={`Remove ${l.title} from watchlist`} onClick={() => remove(l._id)} className="flex h-8 w-8 flex-none items-center justify-center rounded-full bg-wash text-red hover:bg-line">
                        <Heart size={16} fill="currentColor" aria-hidden="true" />
                      </button>
                    </div>
                    <div className="mt-1.5 flex items-baseline justify-between">
                      <span className="font-mono text-[17px] font-semibold tabular-nums">{formatCAD(l.current_bid)}</span>
                      <Countdown endTime={l.end_time} tone="red" className="text-[13px]" />
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <section className="mt-14">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="m-0 font-display text-2xl font-bold tracking-[-0.02em]">Saved searches</h2>
              <span className="text-[13px] text-ink-3">Save a search from Browse to find it again here</span>
            </div>
            {searches.length === 0 ? (
              <EmptyState className="mt-4" icon={Search} title="No saved searches" description="Search for something on Browse and save it to run it again in one tap." />
            ) : (
              <ul className="m-0 mt-4 list-none rounded-[18px] border border-line p-0">
                {searches.map((s, i) => (
                  <li key={s._id} className={`flex flex-wrap items-center gap-x-5 gap-y-2 px-5 py-4 sm:px-[22px] ${i ? "border-t border-line" : ""}`}>
                    <Search size={20} strokeWidth={1.8} className="flex-none" aria-hidden="true" />
                    <div className="min-w-0 flex-1 basis-48">
                      <div className="font-semibold">{s.name || s.query}</div>
                      <div className="mt-0.5 text-[13px] text-ink-3">{[s.query && `"${s.query}"`, searchFilters(s)].filter(Boolean).join(" · ")}</div>
                    </div>
                    <Link to={searchHref(s)} className="text-sm font-semibold text-ink underline hover:text-red">Run</Link>
                    <button type="button" onClick={() => delSearch(s._id)} className="text-sm text-ink-3 hover:text-red">Delete</button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </AppShell>
  );
}
