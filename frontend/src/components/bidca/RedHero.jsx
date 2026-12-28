/**
 * RedHero - the home page's first screen: headline and search on red, with live items standing beside them, each with a
 * price tag that changes when a real bid lands. Items with a cut-out (lib/heroCutouts.js) stand free; otherwise
 * the listing photos are shown as a fan of cards. With nothing live it shows False Creek.
 * Props: lots (live lots, prices already live), cities, categories, loading.
 */
import React from "react";
import { Link } from "react-router-dom";
import HangTag from "./HangTag";
import HeroSearch, { CategoryLinks } from "./HeroSearch";
import { LotPhoto } from "./LotCard";
import { HERO_CUTOUTS } from "../../lib/heroCutouts";
import { HERO_PHOTO } from "../../lib/photos";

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
          <h1 className="m-0 text-[clamp(42px,min(5vw,11vh),108px)] font-extrabold leading-[1.02] tracking-[-0.04em] [text-wrap:balance]">Bid on great finds from people near you</h1>
          <p className="mb-7 mt-5 max-w-[560px] text-[18px] font-medium leading-[1.45] sm:text-[21px] xl:mb-9">Real items, real sellers, all in British Columbia. Win it, then pick it up nearby.</p>
          <HeroSearch cities={cities} />
          <CategoryLinks categories={categories} />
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
