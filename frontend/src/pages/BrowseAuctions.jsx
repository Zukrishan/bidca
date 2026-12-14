import React, { useState, useEffect, useCallback, useMemo } from "react";
import { Link, useSearchParams, useNavigate, useLocation } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { Bookmark, SlidersHorizontal, X, SearchX } from "lucide-react";
import { API, useAuth, formatApiErrorDetail, formatCAD } from "../App";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";
import LotCard from "../components/bidca/LotCard";
import EmptyState from "../components/bidca/EmptyState";
import BrowseFilters, { CONDITIONS } from "../components/bidca/BrowseFilters";
import { withId, GridSkeleton, InlineError } from "../components/bidca/HomeParts";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetDescription } from "../components/ui/sheet";

const SORTS = [["ending_soonest", "Ending soonest"], ["newly_listed", "Newly listed"], ["lowest_price", "Price: low to high"], ["highest_price", "Price: high to low"], ["most_bids", "Most bids"]];
const FILTER_KEYS = ["q", "category", "city", "min_price", "max_price", "listing_type", "condition", "free_shipping"];
const LIMIT = 24;

export default function BrowseAuctions() {
  const [params, setParams] = useSearchParams();
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [data, setData] = useState({ listings: [], total: 0, pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [categories, setCategories] = useState([]);
  const [cities, setCities] = useState([]);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    axios.get(`${API}/categories`).then((r) => setCategories(Object.keys(r.data.categories || {}))).catch(() => {});
    axios.get(`${API}/cities`).then((r) => setCities(r.data.cities || [])).catch(() => {});
  }, []);

  const page = Math.max(1, parseInt(params.get("page") || "1", 10) || 1);
  const sort = params.get("sort") || "ending_soonest";
  const query = params.toString();

  const load = useCallback(() => {
    setLoading(true); setError(false);
    const q = new URLSearchParams(query);
    q.set("limit", String(LIMIT));
    axios.get(`${API}/listings?${q.toString()}`)
      .then((r) => setData(r.data))
      .catch(() => setError(true))
      .finally(() => setLoading(false));
  }, [query]);
  useEffect(() => { load(); }, [load]);

  const setMany = useCallback((obj) => {
    setParams((prev) => {
      const n = new URLSearchParams(prev);
      Object.entries(obj).forEach(([k, v]) => { if (v) n.set(k, v); else n.delete(k); });
      if (!("page" in obj)) n.delete("page");
      return n;
    }, { replace: false });
  }, [setParams]);
  const setParam = useCallback((k, v) => setMany({ [k]: v }), [setMany]);

  const chips = useMemo(() => {
    const c = [];
    const g = (k) => params.get(k);
    if (g("q")) c.push(["q", `"${g("q")}"`]);
    if (g("category")) c.push(["category", g("category")]);
    if (g("city")) c.push(["city", g("city")]);
    if (g("condition")) c.push(["condition", CONDITIONS.find((x) => x[0] === g("condition"))?.[1] || g("condition")]);
    if (g("listing_type")) c.push(["listing_type", g("listing_type") === "auction" ? "Auction" : g("listing_type") === "fixed_price" ? "Buy It Now" : g("listing_type")]);
    if (g("min_price") || g("max_price")) c.push(["price", `${g("min_price") ? formatCAD(g("min_price")) : "Any"} - ${g("max_price") ? formatCAD(g("max_price")) : "Any"}`]);
    if (g("free_shipping")) c.push(["free_shipping", "Free shipping"]);
    return c;
  }, [params]);
  const removeChip = (k) => setMany(k === "price" ? { min_price: "", max_price: "" } : { [k]: "" });
  const clearAll = () => setParams((prev) => { const n = new URLSearchParams(); if (prev.get("sort")) n.set("sort", prev.get("sort")); return n; });
  const activeCount = FILTER_KEYS.filter((k) => k !== "q" && params.get(k)).length;

  const saveSearch = async () => {
    if (!isAuthenticated) { navigate("/login", { state: { from: location } }); return; }
    const name = [params.get("q"), params.get("category")].filter(Boolean).join(" in ") || "All auctions";
    setSaving(true);
    try {
      await axios.post(`${API}/saved-searches`, {
        name, query: params.get("q") || "", category: params.get("category") || null,
        min_price: params.get("min_price") ? Number(params.get("min_price")) : null,
        max_price: params.get("max_price") ? Number(params.get("max_price")) : null,
      });
      toast.success("Search saved. We will notify you about new matches.");
    } catch (e) {
      toast.error(formatApiErrorDetail(e.response?.data?.detail) || "Could not save this search");
    } finally { setSaving(false); }
  };

  const goPage = (p) => { setMany({ page: p > 1 ? String(p) : "" }); window.scrollTo({ top: 0 }); };
  const pageNums = useMemo(() => {
    const total = data.pages || 1; const out = [];
    for (let i = 1; i <= total; i++) if (i === 1 || i === total || Math.abs(i - page) <= 1) out.push(i);
    return out.reduce((a, n, i) => { if (i && n - out[i - 1] > 1) a.push("gap" + n); a.push(n); return a; }, []);
  }, [data.pages, page]);

  const title = params.get("q") ? `Results for "${params.get("q")}"` : params.get("category") || "All auctions";
  const filters = <BrowseFilters params={params} setParam={setParam} setMany={setMany} categories={categories} cities={cities} />;

  return (
    <div className="min-h-screen bg-white text-ink" data-testid="browse-page">
      <Navbar />
      <main>
        <div className="mx-auto max-w-[1280px] px-5 pt-6 sm:px-8 sm:pt-9">
          <div className="text-[13px] text-ink-3"><Link to="/" className="text-ink-3 hover:text-red">Home</Link> / {params.get("category") ? <Link to="/auctions" className="text-ink-3 hover:text-red">All auctions</Link> : "All auctions"}</div>
          <div className="mt-3 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="m-0 font-display text-[32px] font-extrabold tracking-[-0.03em] sm:text-[44px]">{title}</h1>
              <p className="mb-0 mt-2 text-ink-2">{loading ? "Loading lots" : `${data.total} live ${data.total === 1 ? "lot" : "lots"} from BC sellers`}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              <button type="button" onClick={() => setSheetOpen(true)} className="relative flex h-11 items-center gap-2 rounded-full border border-line-strong bg-white px-[18px] text-sm font-semibold lg:hidden">
                <SlidersHorizontal size={16} aria-hidden="true" />Filters
                {activeCount > 0 && <span className="flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-red px-1 text-[11px] font-bold text-white">{activeCount}</span>}
              </button>
              <button type="button" onClick={saveSearch} disabled={saving} className="flex h-11 items-center gap-2 rounded-full border border-line-strong bg-white px-[18px] text-sm font-semibold hover:bg-wash disabled:opacity-60">
                <Bookmark size={16} aria-hidden="true" />Save this search
              </button>
              <label className="flex items-center gap-2 text-sm text-ink-2">Sort
                <select value={sort} onChange={(e) => setParam("sort", e.target.value === "ending_soonest" ? "" : e.target.value)} className="h-11 rounded-full border border-line-strong bg-white px-3.5 text-sm font-semibold text-ink">
                  {SORTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </label>
            </div>
          </div>
          {chips.length > 0 && (
            <div className="mt-5 flex flex-wrap gap-2" aria-label="Active filters">
              {chips.map(([k, label]) => (
                <button key={k} type="button" onClick={() => removeChip(k)} aria-label={`Remove filter ${label}`} className="flex items-center gap-2 rounded-full bg-ink px-3 py-2 text-[13px] text-white">
                  {label}<X size={13} className="text-[#aaa]" aria-hidden="true" />
                </button>
              ))}
              <button type="button" onClick={clearAll} className="px-3 py-2 text-[13px] underline">Clear all</button>
            </div>
          )}
        </div>

        <div className="mx-auto flex max-w-[1280px] items-start gap-10 px-5 pb-[72px] pt-7 sm:px-8">
          <aside className="hidden w-[260px] shrink-0 lg:block" aria-label="Filters">{filters}</aside>
          <div className="min-w-0 flex-1">
            {error ? <InlineError message="Could not load listings." onRetry={load} /> : loading ? <GridSkeleton count={9} /> : data.listings.length === 0 ? (
              <EmptyState icon={SearchX} title="No lots match these filters" description="Try removing a filter or searching for something else."
                action={chips.length > 0 ? <button type="button" onClick={clearAll} className="rounded-full bg-ink px-5 py-2.5 text-sm font-semibold text-white">Clear all filters</button> : null} />
            ) : (
              <div className="grid grid-cols-2 gap-x-4 gap-y-8 sm:grid-cols-[repeat(auto-fill,minmax(230px,1fr))] sm:gap-x-6 sm:gap-y-9">
                {data.listings.map((l) => <LotCard key={l._id} listing={withId(l)} />)}
              </div>
            )}
            {!loading && !error && data.pages > 1 && (
              <nav aria-label="Pagination" className="mt-12 flex flex-wrap items-center justify-center gap-1.5 font-mono text-sm">
                {page > 1 && <button type="button" onClick={() => goPage(page - 1)} className="h-10 rounded-full border border-line-strong px-3.5 font-sans">← Prev</button>}
                {pageNums.map((n) => typeof n === "string" ? <span key={n} className="px-1 text-ink-3">…</span> : (
                  <button key={n} type="button" onClick={() => goPage(n)} aria-current={n === page ? "page" : undefined}
                    className={`h-10 w-10 rounded-full ${n === page ? "bg-ink text-white" : "hover:bg-wash"}`}>{n}</button>
                ))}
                {page < data.pages && <button type="button" onClick={() => goPage(page + 1)} className="h-10 rounded-full border border-line-strong px-3.5 font-sans">Next →</button>}
              </nav>
            )}
          </div>
        </div>
      </main>
      <Footer />

      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <SheetContent side="left" className="w-[320px] max-w-[88vw] overflow-y-auto bg-white">
          <SheetHeader className="mb-6 text-left">
            <SheetTitle className="font-display text-xl font-bold">Filters</SheetTitle>
            <SheetDescription className="sr-only">Narrow the auction list</SheetDescription>
          </SheetHeader>
          {filters}
          <button type="button" onClick={() => setSheetOpen(false)} className="mt-8 w-full rounded-full bg-ink py-3 text-base font-semibold text-white">Show {data.total} {data.total === 1 ? "lot" : "lots"}</button>
        </SheetContent>
      </Sheet>
    </div>
  );
}
