/**
 * CoastHero - landing style "Around BC": the coast beside the headline and search. CityTiles goes further down the same page.
 * Props: cities, categories; CityTiles: lots (all loaded live lots, for the counts).
 */
import React from "react";
import { Link } from "react-router-dom";
import HeroSearch, { CategoryLinks } from "./HeroSearch";
import { HERO_PHOTO, REGIONS } from "../../lib/photos";

export default function CoastHero({ cities, categories }) {
  return (
    <section className="grid bg-[#0F3D36] text-white lg:h-[clamp(560px,calc(100vh-150px),900px)] lg:grid-cols-2 lg:grid-rows-[minmax(0,1fr)]" data-testid="hero" data-landing="coast">
      <div className="hero-rise flex flex-col justify-center px-5 py-10 sm:px-8 lg:pl-[max(32px,3vw)] lg:pr-14">
        <h1 className="m-0 text-[clamp(42px,min(4.8vw,11vh),104px)] font-extrabold leading-[1.02] tracking-[-0.04em] [text-wrap:balance]">Good things, closer to home</h1>
        <p className="mb-7 mt-5 max-w-[560px] text-[18px] font-medium leading-[1.45] sm:text-[21px] xl:mb-9">Bid on items from people across British Columbia, then pick them up in your own city.</p>
        <div><HeroSearch cities={cities} /><CategoryLinks categories={categories} /></div>
      </div>
      <img src={HERO_PHOTO.src} alt={HERO_PHOTO.alt} className="h-[320px] w-full object-cover sm:h-[420px] lg:h-full" />
    </section>
  );
}

const SPAN = ["lg:col-span-5", "lg:col-span-4", "lg:col-span-3", "lg:col-span-4", "lg:col-span-4", "lg:col-span-4"];

export function CityTiles({ lots }) {
  return (
    <section className="wrap pt-14 sm:pt-20" data-testid="city-tiles">
      <h2 className="type-page m-0 mb-6">Start with your city</h2>
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-12">
        {REGIONS.map((r, i) => {
          const n = lots.filter((l) => l.city === r.city).length;
          return (
            <Link key={r.city} to={`/auctions?city=${encodeURIComponent(r.city)}`} className={`group relative block h-[180px] overflow-hidden rounded-2xl bg-wash text-ink hover:text-ink ${i < 3 ? "lg:h-[max(300px,20vw)]" : "lg:h-[max(200px,13vw)]"} ${SPAN[i]}`}>
              <img src={r.src} alt="" loading="lazy" className="h-full w-full object-cover transition-transform duration-500 ease-out motion-safe:group-hover:scale-[1.04]" />
              <span className="absolute bottom-3 left-3 rounded-md bg-card px-4 py-2.5 leading-tight sm:bottom-4 sm:left-4">
                <span className="block text-[17px] font-extrabold sm:text-[21px]">{r.city}</span>
                <span className="block text-[14px] text-ink-2">{n ? `${n} ${n === 1 ? "lot" : "lots"} open` : "Be the first to sell"}</span>
              </span>
            </Link>
          );
        })}
      </div>
    </section>
  );
}
