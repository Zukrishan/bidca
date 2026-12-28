/**
 * HeroSearch - the big search on every landing style: words and pickup city, opening Browse. Props: cities.
 * CategoryLinks - categories that have something live, for coloured backgrounds. Props: categories.
 */
import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { MapPin, Search } from "lucide-react";

export default function HeroSearch({ cities }) {
  const [q, setQ] = useState("");
  const [city, setCity] = useState("");
  const navigate = useNavigate();
  const submit = (e) => {
    e.preventDefault();
    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (city) params.set("city", city);
    navigate(params.toString() ? `/auctions?${params}` : "/auctions");
  };
  return (
    <form onSubmit={submit} role="search" className="flex flex-wrap items-center gap-2 rounded-2xl bg-card p-2 text-ink focus-within:ring-4 focus-within:ring-white/60">
      <label className="flex h-[56px] min-w-0 flex-[999_1_210px] items-center gap-3 px-4">
        <Search className="h-5 w-5 shrink-0" aria-hidden="true" />
        <span className="sr-only">Search lots</span>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search bikes, guitars, cameras" data-testid="hero-search"
          className="min-w-0 flex-1 bg-transparent text-[17px] font-medium outline-none placeholder:text-ink-3" />
      </label>
      <label className="flex h-[56px] min-w-0 flex-[1_1_150px] items-center gap-2 px-3">
        <MapPin className="h-5 w-5 shrink-0" aria-hidden="true" />
        <span className="sr-only">Pickup city</span>
        <select value={city} onChange={(e) => setCity(e.target.value)} data-testid="hero-city" className="h-full min-w-0 flex-1 cursor-pointer bg-card text-[16px] font-semibold outline-none">
          <option value="">All of BC</option>
          {cities.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </label>
      <button type="submit" className="h-[56px] flex-[1_0_130px] rounded-[18px] bg-ink px-7 text-[17px] font-bold text-on-ink hover:bg-ink-2">Search</button>
    </form>
  );
}

export function CategoryLinks({ categories }) {
  if (categories.length < 2) return null;
  return (
    <nav aria-label="Categories with live lots" className="mt-5 hidden flex-wrap gap-x-5 gap-y-1.5 sm:flex" data-testid="live-categories">
      {categories.slice(0, 5).map((c) => <Link key={c} to={`/auctions?category=${encodeURIComponent(c)}`} className="py-1 text-[16px] font-semibold text-white underline decoration-white/50 decoration-1 underline-offset-4 hover:text-white hover:decoration-white">{c}</Link>)}
    </nav>
  );
}
