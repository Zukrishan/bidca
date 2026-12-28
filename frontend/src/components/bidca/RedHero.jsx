/**
 * RedHero - the home page's first screen: headline and search on red, with live items standing beside them, each with a
 * price tag that changes when a real bid lands. Items with a cut-out (lib/heroCutouts.js) stand free; otherwise
 * the listing photos are shown as a fan of cards. With nothing live it shows False Creek.
 * Props: lots (live lots, prices already live), cities, categories, loading.
 */
import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { MapPin, Search } from "lucide-react";
import HangTag from "./HangTag";
import { LotPhoto } from "./LotCard";
import { HERO_CUTOUTS } from "../../lib/heroCutouts";
import { HERO_PHOTO } from "../../lib/photos";

function SearchForm({ cities }) {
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

function CutoutItem({ lot, order }) {
  const { src, slot, tag } = HERO_CUTOUTS[lot.title];
  return (
    <Link to={`/auctions/${lot._id}`} data-testid="hero-item" aria-label={lot.title} className="hero-item group absolute block"
      style={{ left: `${slot.left}%`, bottom: `${slot.bottom}%`, width: `${slot.width}%`, zIndex: slot.z, animationDelay: `${150 + order * 130}ms` }}>
      <img src={src} alt="" style={{ rotate: `${slot.rotate || 0}deg` }} className="block h-auto w-full drop-shadow-[0_22px_18px_rgba(70,0,6,0.38)] transition-transform duration-500 ease-out motion-safe:group-hover:-translate-y-2" />
      <span className="absolute" style={{ left: `${tag.left}%`, top: `${tag.top}%` }}><HangTag lot={lot} tilt={tag.tilt} /></span>
    </Link>
  );
}

// Fan of photo cards, back to front, in % of the item area.
const FAN = [
  { left: 48, top: 0, width: 38, tilt: 6 }, { left: 6, top: 3, width: 38, tilt: -7 }, { left: 58, top: 42, width: 38, tilt: 4 }, { left: 16, top: 30, width: 46, tilt: -3 },
];

function PhotoItem({ lot, place, order }) {
  return (
    <Link to={`/auctions/${lot._id}`} data-testid="hero-item" aria-label={lot.title} className="hero-item absolute block"
      style={{ left: `${place.left}%`, top: `${place.top}%`, width: `${place.width}%`, zIndex: order, animationDelay: `${150 + order * 130}ms` }}>
      <span className="group block rounded-2xl bg-[#FFF6F2] p-2.5 shadow-[0_18px_40px_rgba(70,0,6,0.35)]" style={{ transform: `rotate(${place.tilt}deg)` }}>
        <LotPhoto listing={lot} eager className="aspect-[4/3] rounded-[16px]" />
      </span>
      <span className="absolute -bottom-3 left-4"><HangTag lot={lot} tilt={place.tilt} /></span>
    </Link>
  );
}

export default function RedHero({ lots, cities, categories, loading = false }) {
  const cut = lots.filter((l) => HERO_CUTOUTS[l.title]);
  const free = cut.length >= 2; // one cut-out alone would look lost
  const fan = lots.slice(0, 4).reverse();
  return (
    <section className="overflow-hidden bg-hero text-white" data-testid="hero">
      <div className="wrap grid gap-x-10 gap-y-10 pt-10 lg:h-[clamp(560px,calc(100vh-150px),900px)] lg:grid-cols-[minmax(0,45fr)_minmax(0,55fr)] lg:items-center lg:pt-0">
        <div className="relative z-10">
          <h1 className="m-0 text-[clamp(42px,min(5vw,11vh),108px)] font-extrabold leading-[1.02] tracking-[-0.04em]">Bid on great finds from people near you</h1>
          <p className="mb-7 mt-5 max-w-[560px] text-[18px] font-medium leading-[1.45] sm:text-[21px] xl:mb-9">Real items, real sellers, all in British Columbia. Win it, then pick it up nearby.</p>
          <SearchForm cities={cities} />
          {categories.length > 1 && (
            <nav aria-label="Categories with live lots" className="mt-5 hidden flex-wrap gap-x-5 gap-y-1.5 sm:flex" data-testid="live-categories">
              {categories.slice(0, 5).map((c) => <Link key={c} to={`/auctions?category=${encodeURIComponent(c)}`} className="py-1 text-[16px] font-semibold text-white underline decoration-white/50 decoration-1 underline-offset-4 hover:text-white hover:decoration-white">{c}</Link>)}
            </nav>
          )}
        </div>
        <div className="mx-auto grid aspect-[10/8] w-full place-items-end justify-items-center max-lg:max-w-[620px] lg:aspect-auto lg:h-full lg:justify-items-end" style={{ containerType: "size" }}>
          <div className={`relative aspect-[10/8] w-[min(100cqw,125cqh)] ${free ? "" : "mb-10"}`} data-testid="hero-items">
            {free ? cut.map((l, i) => <CutoutItem key={l._id} lot={l} order={i} />)
              : fan.length ? fan.map((l, i) => <PhotoItem key={l._id} lot={l} order={i} place={FAN[FAN.length - fan.length + i]} />)
                : !loading && <img src={HERO_PHOTO.src} alt={HERO_PHOTO.alt} className="h-full w-full rounded-3xl object-cover" />}
          </div>
        </div>
      </div>
    </section>
  );
}
