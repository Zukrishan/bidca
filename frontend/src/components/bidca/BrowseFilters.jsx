/**
 * BrowseFilters - filter panel for the browse page (desktop sidebar and phone sheet body).
 * Props: params (URLSearchParams-like get), setParam(key, value|""), setMany(obj), categories (array of names), cities (array).
 * Price inputs are applied on blur / Enter.
 */
import React, { useState, useEffect } from "react";

export const CONDITIONS = [["new", "New"], ["like_new", "Like new"], ["good", "Good"], ["fair", "Fair"], ["poor", "For parts"]];
export const TYPES = [["", "All"], ["auction", "Auction"], ["fixed_price", "Buy It Now"]];

const H = "type-small mb-2.5 mt-0 text-ink";
const pill = (on) => `min-h-[38px] rounded-md border px-3 text-[15px] ${on ? "border-ink bg-ink font-semibold text-on-ink" : "border-line-strong text-ink-2 hover:border-ink hover:text-ink"}`;

export default function BrowseFilters({ params, setParam, setMany, categories, cities }) {
  const [min, setMin] = useState(params.get("min_price") || "");
  const [max, setMax] = useState(params.get("max_price") || "");
  useEffect(() => { setMin(params.get("min_price") || ""); setMax(params.get("max_price") || ""); }, [params]);
  const category = params.get("category") || "";
  const condition = params.get("condition") || "";
  const type = params.get("listing_type") || "";
  const applyPrice = (e) => { e?.preventDefault(); setMany({ min_price: min.replace(/[^\d.]/g, ""), max_price: max.replace(/[^\d.]/g, "") }); };

  return (
    <div className="flex flex-col gap-8 text-[16px]">
      <div>
        <h2 className={H}>Category</h2>
        <div className="flex flex-col">
          {[["", "All categories"], ...categories.map((c) => [c, c])].map(([v, label]) => (
            <button key={v || "all"} type="button" onClick={() => setParam("category", v)} aria-pressed={category === v}
              className={`border-b border-line py-2 text-left decoration-2 underline-offset-4 ${category === v ? "font-semibold text-ink underline" : "text-ink-2 hover:text-ink hover:underline"}`}>{label}</button>
          ))}
        </div>
      </div>
      <form onSubmit={applyPrice}>
        <h2 className={H}>Current bid</h2>
        <div className="flex items-center gap-2">
          <label className="flex-1"><span className="sr-only">Minimum price</span>
            <input inputMode="decimal" placeholder="$ min" value={min} onChange={(e) => setMin(e.target.value)} onBlur={applyPrice}
              className="h-11 w-full rounded-lg border border-line-strong px-3 font-mono text-[16px]" /></label>
          <span className="text-ink-3">to</span>
          <label className="flex-1"><span className="sr-only">Maximum price</span>
            <input inputMode="decimal" placeholder="$ max" value={max} onChange={(e) => setMax(e.target.value)} onBlur={applyPrice}
              className="h-11 w-full rounded-lg border border-line-strong px-3 font-mono text-[16px]" /></label>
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
          <select value={params.get("city") || ""} onChange={(e) => setParam("city", e.target.value)} className="h-11 w-full rounded-lg border border-line-strong bg-card px-2.5">
            <option value="">Anywhere in BC</option>
            {cities.map((c) => <option key={c} value={c}>{c}</option>)}
          </select></label>
      </div>
    </div>
  );
}
