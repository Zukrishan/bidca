/**
 * BrowseFilters - filter panel for the browse page (desktop sidebar and phone sheet body).
 * Props: params (URLSearchParams-like get), setParam(key, value|""), setMany(obj), categories (array of names), cities (array).
 * Price inputs are applied on blur / Enter.
 */
import React, { useState, useEffect } from "react";

export const CONDITIONS = [["new", "New"], ["like_new", "Like new"], ["good", "Good"], ["fair", "Fair"], ["poor", "For parts"]];
export const TYPES = [["", "All"], ["auction", "Auction"], ["fixed_price", "Buy It Now"]];

const H = "mb-3 mt-0 text-xs font-semibold uppercase tracking-[0.12em] text-ink-3";
const pill = (on) => `rounded-full border px-3 py-2 text-sm ${on ? "border-ink font-semibold text-ink" : "border-line-strong text-ink-2 hover:bg-wash"}`;

export default function BrowseFilters({ params, setParam, setMany, categories, cities }) {
  const [min, setMin] = useState(params.get("min_price") || "");
  const [max, setMax] = useState(params.get("max_price") || "");
  useEffect(() => { setMin(params.get("min_price") || ""); setMax(params.get("max_price") || ""); }, [params]);
  const category = params.get("category") || "";
  const condition = params.get("condition") || "";
  const type = params.get("listing_type") || "";
  const applyPrice = (e) => { e?.preventDefault(); setMany({ min_price: min.replace(/[^\d.]/g, ""), max_price: max.replace(/[^\d.]/g, "") }); };

  return (
    <div className="flex flex-col gap-7 text-sm">
      <div>
        <h2 className={H}>Category</h2>
        <div className="flex flex-col gap-0.5">
          {[["", "All categories"], ...categories.map((c) => [c, c])].map(([v, label]) => (
            <button key={v || "all"} type="button" onClick={() => setParam("category", v)} aria-pressed={category === v}
              className={`rounded-lg px-2.5 py-2 text-left ${category === v ? "bg-wash font-semibold" : "hover:bg-surface"}`}>{label}</button>
          ))}
        </div>
      </div>
      <form onSubmit={applyPrice}>
        <h2 className={H}>Current bid</h2>
        <div className="flex items-center gap-2">
          <label className="flex-1"><span className="sr-only">Minimum price</span>
            <input inputMode="decimal" placeholder="$ min" value={min} onChange={(e) => setMin(e.target.value)} onBlur={applyPrice}
              className="h-[42px] w-full rounded-[10px] border border-line-strong px-3 font-mono text-sm" /></label>
          <span className="text-ink-3">to</span>
          <label className="flex-1"><span className="sr-only">Maximum price</span>
            <input inputMode="decimal" placeholder="$ max" value={max} onChange={(e) => setMax(e.target.value)} onBlur={applyPrice}
              className="h-[42px] w-full rounded-[10px] border border-line-strong px-3 font-mono text-sm" /></label>
        </div>
        <button type="submit" className="sr-only">Apply price</button>
      </form>
      <div>
        <h2 className={H}>Condition</h2>
        <div className="flex flex-wrap gap-2">
          <button type="button" aria-pressed={!condition} onClick={() => setParam("condition", "")} className={pill(!condition)}>Any</button>
          {CONDITIONS.map(([v, l]) => <button key={v} type="button" aria-pressed={condition === v} onClick={() => setParam("condition", v)} className={pill(condition === v)}>{l}</button>)}
        </div>
      </div>
      <div>
        <h2 className={H}>Format</h2>
        <div className="flex flex-wrap gap-2">
          {TYPES.map(([v, l]) => <button key={v || "all"} type="button" aria-pressed={type === v} onClick={() => setParam("listing_type", v)} className={pill(type === v)}>{l}</button>)}
        </div>
      </div>
      <div>
        <h2 className={H}>Location</h2>
        <label><span className="sr-only">City</span>
          <select value={params.get("city") || ""} onChange={(e) => setParam("city", e.target.value)} className="h-[42px] w-full rounded-[10px] border border-line-strong bg-white px-2.5">
            <option value="">Anywhere in BC</option>
            {cities.map((c) => <option key={c} value={c}>{c}</option>)}
          </select></label>
        <label className="mt-3 flex items-center gap-2.5">
          <input type="checkbox" checked={params.get("free_shipping") === "true"} onChange={(e) => setParam("free_shipping", e.target.checked ? "true" : "")} className="h-[18px] w-[18px] accent-[#111]" />
          Free shipping only
        </label>
      </div>
    </div>
  );
}
