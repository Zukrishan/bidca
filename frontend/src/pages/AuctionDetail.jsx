import React, { useState, useEffect, useRef, useCallback, useMemo } from "react";
import { useParams, Link, useNavigate, useLocation } from "react-router-dom";
import { io } from "socket.io-client";
import axios from "axios";
import { toast } from "sonner";
import { Pencil } from "lucide-react";
import { API, useAuth, formatApiErrorDetail, formatCAD } from "../App";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";
import Spinner from "../components/bidca/Spinner";
import EmptyState from "../components/bidca/EmptyState";
import AuctionGallery from "../components/bidca/AuctionGallery";
import AuctionBidPanel from "../components/bidca/AuctionBidPanel";
import { TrustBadges } from "../components/bidca/Reputation";
import { ExchangeBlock } from "../components/bidca/ExchangeMethods";
import { ConfirmDialog, ReportDialog } from "../components/bidca/AuctionDialogs";
import { formatDate, formatRelative, maskName } from "../lib/format";

import usePageTitle from "../hooks/usePageTitle";
const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || window.location.origin;
const COND = { new: "New", like_new: "Like new", good: "Good", fair: "Fair", poor: "For parts" };
const initials = (n) => (n || "?").split(/\s+/).map((p) => p[0]).slice(0, 2).join("").toUpperCase();

export default function AuctionDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated } = useAuth();
  const socketRef = useRef(null);

  const [listing, setListing] = useState(null);
  usePageTitle(listing?.title);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState(false);
  const [isWatching, setIsWatching] = useState(false);
  const [report, setReport] = useState(false);
  const [endConfirm, setEndConfirm] = useState(false);
  const [ending, setEnding] = useState(false);
  const [more, setMore] = useState([]);
  const [categoryFields, setCategoryFields] = useState({});
  useEffect(() => { axios.get(`${API}/categories/fields`).then((r) => setCategoryFields(r.data.fields || {})).catch(() => {}); }, []);

  const fetchListing = useCallback(async (quiet = false) => {
    if (!quiet) { setLoading(true); setError(false); setNotFound(false); }
    try {
      const { data } = await axios.get(`${API}/listings/${id}`);
      setListing(data);
      setIsWatching(!!data.is_watching);
    } catch (e) {
      if (!quiet) { if (e.response?.status === 404 || e.response?.status === 400) setNotFound(true); else setError(true); }
    } finally { setLoading(false); }
  }, [id]);

  useEffect(() => { fetchListing(); window.scrollTo({ top: 0 }); }, [fetchListing]);

  // Live updates
  useEffect(() => {
    const socket = io(BACKEND_URL, { path: "/api/socket.io" });
    socketRef.current = socket;
    socket.on("connect", () => socket.emit("join_auction", { auction_id: id }));
    socket.on("bid_update", (data) => {
      if (data.listing_id !== id) return;
      setListing((prev) => {
        if (!prev) return prev;
        const row = { amount: data.current_bid, bidder_name: data.highest_bidder_name || "", created_at: new Date().toISOString(), is_auto_bid: false };
        return {
          ...prev,
          current_bid: data.current_bid, bid_count: data.bid_count, bid_increment: data.bid_increment, reserve_met: data.reserve_met,
          ...(data.highest_bidder_id ? { highest_bidder_id: data.highest_bidder_id } : {}),
          ...(data.highest_bidder_name ? { highest_bidder_name: data.highest_bidder_name } : {}),
          bid_history: [row, ...(prev.bid_history || [])],
        };
      });
      toast.info(`New bid: ${formatCAD(data.current_bid)}`);
    });
    socket.on("auction_ended", (data) => {
      if (data.listing_id !== id) return;
      toast.info("This auction has ended");
      fetchListing(true);
    });
    return () => {
      if (socket.connected) socket.emit("leave_auction", { auction_id: id });
      socket.disconnect();
    };
  }, [id, fetchListing]);

  // More from seller (API has no seller filter yet, so filter client-side)
  const sellerId = listing?.seller_id;
  useEffect(() => {
    if (!sellerId) return;
    axios.get(`${API}/listings?seller_id=${sellerId}&limit=12`)
      .then((r) => setMore((r.data.listings || []).filter((l) => l.seller_id === sellerId && l._id !== id).slice(0, 4)))
      .catch(() => setMore([]));
  }, [sellerId, id]);

  const requireAuth = useCallback(() => {
    if (isAuthenticated) return true;
    toast.info("Sign in to continue");
    navigate("/login", { state: { from: location } });
    return false;
  }, [isAuthenticated, navigate, location]);

  const handleWatch = async () => {
    if (!requireAuth()) return;
    try {
      const { data } = await axios.post(`${API}/listings/${id}/watch`);
      setIsWatching(data.watching);
      setListing((p) => p && { ...p, watchers_count: Math.max(0, (p.watchers_count || 0) + (data.watching ? 1 : -1)) });
      toast.success(data.message);
    } catch (e) { toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not update watchlist"); }
  };

  const endEarly = async () => {
    setEnding(true);
    try {
      await axios.post(`${API}/listings/${id}/end`);
      toast.success("Listing ended");
      setEndConfirm(false);
      fetchListing(true);
    } catch (e) { toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not end listing"); setEndConfirm(false); }
    finally { setEnding(false); }
  };

  const bidderCount = useMemo(() => new Set((listing?.bid_history || []).map((b) => b.bidder_name)).size, [listing]);

  if (loading) return <div className="min-h-screen bg-white"><Navbar /><Spinner fullPage inline /></div>;
  if (notFound || error || !listing) {
    return (
      <div className="min-h-screen bg-white"><Navbar />
        <div className="mx-auto max-w-[640px] px-5 py-20">
          <EmptyState title={notFound ? "We couldn't find that listing" : "Could not load this listing"}
            description={notFound ? "It may have been removed." : "Check your connection and try again."}
            action={notFound ? <Link to="/auctions" className="rounded-full bg-ink px-5 py-2.5 text-sm font-semibold text-white hover:text-white">Browse auctions</Link>
              : <button type="button" onClick={() => fetchListing()} className="rounded-full bg-ink px-5 py-2.5 text-sm font-semibold text-white">Try again</button>} />
        </div>
      </div>
    );
  }

  const l = listing;
  const isSeller = !!l.is_seller;
  const active = l.status === "active";
  const si = l.seller_info;
  const details = [
    ["Category", l.category], ["Subcategory", l.subcategory], ["Condition", COND[l.condition] || l.condition],
    ["Format", l.listing_type === "fixed_price" ? "Buy It Now" : l.listing_type === "auction_bin" ? "Auction + Buy It Now" : "Auction"],
    ["Starting bid", formatCAD(l.starting_bid)], l.listing_type !== "fixed_price" && ["Bid increment", formatCAD(l.bid_increment || 1)],
    l.reserve_price && ["Reserve", l.reserve_met ? "Met" : "Not met"], ["Location", [l.city, "BC"].filter(Boolean).join(", ")],
  ].filter((d) => d && d[1]);
  const attrDefs = l.category ? categoryFields[l.category] || [] : [];
  const itemDetails = attrDefs
    .map((d) => {
      const v = l.attributes?.[d.key];
      if (v === undefined || v === null || v === "") return null;
      const shown = d.type === "number" ? `${Number(v).toLocaleString("en-CA", { useGrouping: d.key !== "year" })}${d.unit ? ` ${d.unit}` : ""}` : String(v);
      return [d.label, shown];
    })
    .filter(Boolean);

  return (
    <div className="min-h-screen bg-white text-ink" data-testid="auction-detail">
      <Navbar />
      <main>
        <div className="mx-auto max-w-[1280px] px-5 pt-6 text-[13px] text-ink-3 sm:px-8 sm:pt-7">
          <Link to="/auctions" className="text-ink-3 hover:text-red">All auctions</Link>
          {l.category && <> / <Link to={`/auctions?category=${encodeURIComponent(l.category)}`} className="text-ink-3 hover:text-red">{l.category}</Link></>}
          {l.subcategory && <> / {l.subcategory}</>}
        </div>

        <div className="mx-auto flex max-w-[1280px] flex-wrap items-start gap-10 px-5 pb-14 pt-5 sm:px-8 lg:gap-12">
          <div className="order-2 min-w-0 flex-[1_1_560px] lg:order-1">
            <div className="hidden lg:block"><AuctionGallery images={l.images || []} title={l.title} /></div>

            <section className="lg:mt-12">
              <h2 className="mb-3.5 mt-0 font-display text-2xl font-bold tracking-[-0.02em]">About this item</h2>
              <p className="m-0 max-w-[640px] whitespace-pre-line text-[17px] leading-[1.65] text-[#333]">{l.description}</p>
              <dl className="m-0 mt-7 grid grid-cols-2 border-t border-line sm:grid-cols-[repeat(auto-fill,minmax(200px,1fr))]">
                {details.map(([k, v]) => (
                  <div key={k} className="border-b border-line py-3.5 pr-3">
                    <dt className="text-xs uppercase tracking-[0.08em] text-ink-3">{k}</dt>
                    <dd className="m-0 mt-1 font-medium">{v}</dd>
                  </div>
                ))}
              </dl>
              {itemDetails.length > 0 && (
                <div className="mt-8" data-testid="item-details">
                  <h3 className="mb-2 mt-0 font-display text-lg font-bold tracking-[-0.01em]">{l.category} details</h3>
                  <dl className="m-0 grid grid-cols-2 border-t border-line sm:grid-cols-[repeat(auto-fill,minmax(200px,1fr))]">
                    {itemDetails.map(([k, v]) => (
                      <div key={k} className="border-b border-line py-3.5 pr-3">
                        <dt className="text-xs uppercase tracking-[0.08em] text-ink-3">{k}</dt>
                        <dd className="m-0 mt-1 font-medium">{v}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              )}
            </section>

            {l.listing_type !== "fixed_price" && (
              <section className="mt-12">
                <div className="flex items-baseline justify-between">
                  <h2 className="mb-3.5 mt-0 font-display text-2xl font-bold tracking-[-0.02em]">Bid history</h2>
                  <span className="text-sm text-ink-3">{l.bid_count} {l.bid_count === 1 ? "bid" : "bids"}{bidderCount ? ` · ${bidderCount} ${bidderCount === 1 ? "bidder" : "bidders"}` : ""}</span>
                </div>
                {(l.bid_history || []).length === 0 ? (
                  <p className="m-0 rounded-xl bg-surface p-4 text-sm text-ink-2">No bids yet. Be the first.</p>
                ) : (
                  <table className="w-full border-collapse text-[15px]">
                    <thead>
                      <tr className="text-left text-xs uppercase tracking-[0.08em] text-ink-3">
                        <th scope="col" className="border-b border-line py-2.5 font-medium">Bidder</th>
                        <th scope="col" className="border-b border-line py-2.5 text-right font-medium">Amount</th>
                        <th scope="col" className="border-b border-line py-2.5 text-right font-medium">When</th>
                      </tr>
                    </thead>
                    <tbody>
                      {l.bid_history.map((b, i) => (
                        <tr key={`${b.created_at}-${i}`}>
                          <td className="border-b border-[#f2f2f2] py-3.5">{b.bidder_name || "Bidder"}{b.is_auto_bid && <span className="ml-1.5 text-xs text-ink-3">auto</span>}{i === 0 && active && <span className="ml-1.5 text-xs font-semibold text-red-text">Leading</span>}</td>
                          <td className="border-b border-[#f2f2f2] py-3.5 text-right font-mono font-semibold">{formatCAD(b.amount)}</td>
                          <td className="border-b border-[#f2f2f2] py-3.5 text-right text-ink-3">{formatRelative(b.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
                <p className="mb-0 mt-3.5 text-[13px] text-ink-3">Bidder names are masked. Proxy bids rise automatically up to each bidder's maximum.</p>
              </section>
            )}
          </div>

          <aside className="order-1 flex min-w-0 flex-[1_1_380px] flex-col gap-5 lg:order-2 lg:max-w-[460px]">
            <div className="lg:hidden"><AuctionGallery images={l.images || []} title={l.title} /></div>
            <div>
              <div className="flex flex-wrap gap-2">
                {l.condition && <span className="rounded-full bg-wash px-2.5 py-[5px] text-xs font-semibold">{COND[l.condition] || l.condition} condition</span>}
                {l.reserve_price && l.listing_type !== "fixed_price" && (
                  <span className={`rounded-full px-2.5 py-[5px] text-xs font-semibold ${l.reserve_met ? "bg-ok-bg text-ok-fg" : "bg-warn-bg text-warn-fg"}`}>{l.reserve_met ? "Reserve met" : "Reserve not met"}</span>
                )}
              </div>
              <h1 className="mb-0 mt-3.5 font-display text-[28px] font-extrabold leading-[1.1] tracking-[-0.03em] sm:text-[38px]">{l.title}</h1>
              <p className="mb-0 mt-2.5 text-ink-2">{[l.city && `${l.city}, BC`, `${l.watchers_count || 0} watching`].filter(Boolean).join(" · ")}</p>
            </div>

            {isSeller ? (
              <div className="rounded-[20px] border border-[#e6e6e6] p-5 sm:p-6">
                <div className="text-[13px] text-ink-3">Your listing</div>
                <div className="mt-0.5 font-mono text-[32px] font-semibold tracking-[-0.02em]">{formatCAD(l.current_bid || l.starting_bid)}</div>
                <div className="mt-0.5 text-[13px] text-ink-2">{l.bid_count} {l.bid_count === 1 ? "bid" : "bids"}{active && l.end_time ? ` · ends ${formatDate(l.end_time, { time: true })}` : ` · ${l.status}`}</div>
                <div className="mt-5 flex flex-wrap gap-2.5">
                  <Link to={`/listings/${l._id}/edit`} className="flex h-[46px] flex-[1_1_140px] items-center justify-center gap-2 rounded-xl border border-line-strong font-semibold text-ink hover:bg-wash hover:text-ink"><Pencil size={16} aria-hidden="true" />Edit listing</Link>
                  {active && l.bid_count === 0 && <button type="button" onClick={() => setEndConfirm(true)} className="h-[46px] flex-[1_1_140px] rounded-xl bg-ink font-semibold text-white hover:bg-ink/85">End listing early</button>}
                </div>
                {active && l.bid_count > 0 && <p className="mb-0 mt-3 text-[13px] text-ink-3">Listings with bids can't be ended early.</p>}
              </div>
            ) : (
              <AuctionBidPanel listing={l} isWatching={isWatching} onWatch={handleWatch} onChanged={() => fetchListing(true)} requireAuth={requireAuth} />
            )}

            <ExchangeBlock methods={l.exchange_methods} isSeller={isSeller} />

            <Link to={`/users/${l.seller_id}`} className="flex items-center gap-4 rounded-[20px] border border-[#e6e6e6] px-5 py-5 text-ink hover:text-ink sm:px-6">
              <span className="flex h-[52px] w-[52px] shrink-0 items-center justify-center rounded-full bg-ink font-display text-lg font-bold text-white">{initials(l.seller_name || si?.full_name)}</span>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5 font-semibold">{l.seller_name || si?.full_name}</div>
                <TrustBadges verified={si?.verified ?? l.seller_verified} idChecked={si?.id_checked} tiers={si?.tiers} className="mt-1.5" />
                <div className="mt-0.5 text-sm text-ink-3">{[si?.city || l.seller_city, si?.member_since && `Member since ${formatDate(si.member_since)}`, si && (si.total_ratings > 0 ? `${si.positive_percentage}% positive (${si.total_ratings})` : "No ratings yet")].filter(Boolean).join(" · ")}</div>
              </div>
              <span className="whitespace-nowrap text-sm font-semibold">Profile →</span>
            </Link>
            {!isSeller && <button type="button" onClick={() => requireAuth() && setReport(true)} className="self-start text-[13px] text-ink-3 underline hover:text-ink">Report this listing</button>}
          </aside>
        </div>

        {more.length > 0 && (
          <section className="border-t border-[#efefed] bg-surface">
            <div className="mx-auto max-w-[1280px] px-5 pb-16 pt-12 sm:px-8">
              <h2 className="mb-6 mt-0 font-display text-2xl font-bold tracking-[-0.02em]">More from {l.seller_name || "this seller"}</h2>
              <div className="grid gap-6 sm:grid-cols-[repeat(auto-fill,minmax(280px,1fr))]">
                {more.map((m) => (
                  <Link key={m._id} to={`/auctions/${m._id}`} className="flex items-center gap-4 rounded-2xl bg-white p-3 text-ink hover:text-ink">
                    <div className="h-24 w-24 shrink-0 overflow-hidden rounded-[10px] bg-wash">{m.images?.[0] && <img src={m.images[0]} alt="" className="h-full w-full object-cover" loading="lazy" />}</div>
                    <div className="min-w-0">
                      <div className="line-clamp-2 font-semibold leading-[1.35]">{m.title}</div>
                      <div className="mt-2 font-mono font-semibold">{formatCAD(m.current_bid || m.starting_bid)} <span className="font-sans text-[13px] font-normal text-ink-3">· {m.bid_count} {m.bid_count === 1 ? "bid" : "bids"}</span></div>
                    </div>
                  </Link>
                ))}
              </div>
            </div>
          </section>
        )}
      </main>
      <Footer />

      <ReportDialog open={report} onOpenChange={setReport} listingId={l._id} />
      <ConfirmDialog open={endConfirm} onOpenChange={setEndConfirm} title="End this listing early?" description="The listing closes now as unsold. You can relist it later." confirmLabel="End listing" danger onConfirm={endEarly} busy={ending} />
    </div>
  );
}
