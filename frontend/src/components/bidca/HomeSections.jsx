/**
 * HomeSections - LotMosaic (photo tiles in full rows) and SellBand, for the lower half of the home page.
 */
import React from "react";
import { Link } from "react-router-dom";
import { LotTile } from "./LotCard";

/** Splits n tiles into rows of two and three, so every row is full. */
function rowsOf(n) {
  const rows = [];
  for (let left = n, two = true; left > 0; two = !two) {
    const take = left <= 3 ? left : left === 4 ? 2 : two ? 2 : 3;
    rows.push(take);
    left -= take;
  }
  return rows;
}
const SPANS = { 1: ["lg:col-span-12"], 2: ["lg:col-span-7", "lg:col-span-5"], 3: ["lg:col-span-4", "lg:col-span-4", "lg:col-span-4"] };

export function LotMosaic({ lots }) {
  const spans = [];
  rowsOf(lots.length).forEach((n, r) => {
    const s = n === 2 && r % 4 === 2 ? [...SPANS[2]].reverse() : SPANS[n];
    s.forEach((c) => spans.push(`${c} ${n === 3 ? "lg:h-[max(330px,23vw)]" : "lg:h-[max(430px,29vw)]"}`));
  });
  return (
    <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-12" data-testid="mosaic">
      {lots.map((l, i) => <LotTile key={l._id} listing={l} className={`h-[290px] sm:h-[340px] ${i === 0 && lots.length % 2 ? "max-lg:col-span-2" : ""} ${spans[i]}`} />)}
    </div>
  );
}

const RULES = [
  ["BC residents only", "Every buyer and seller is based in British Columbia."],
  ["Every listing reviewed", "An admin checks each one before it goes live."],
  ["Verified is earned", "Sellers get the badge after 2 completed exchanges."],
];

export function SellBand({ photo }) {
  return (
    <section className={`grid ${photo ? "lg:grid-cols-2" : ""}`}>
      {photo && <img src={photo} alt="" loading="lazy" className="h-[300px] w-full object-cover lg:h-full lg:max-h-[620px]" />}
      <div className={`flex flex-col justify-center px-5 py-14 sm:px-8 sm:py-20 ${photo ? "lg:max-w-[640px] lg:pl-16" : "w-full wrap"}`}>
        <h2 className="type-page m-0">Put your own lot on stage</h2>
        <p className="mb-0 mt-4 max-w-[480px] text-[19px] leading-[1.5] text-ink-2">List it in minutes. Add a reserve if there's a price you won't go below.</p>
        <Link to="/create-listing" className="mt-7 flex min-h-[54px] items-center self-start rounded-md bg-red px-8 text-[17px] font-bold text-white hover:bg-red-deep hover:text-white">Sell an item</Link>
        <dl className="m-0 mt-10 grid gap-x-6 gap-y-4 sm:grid-cols-3">
          {RULES.map(([t, d]) => <div key={t}><dt className="font-semibold">{t}</dt><dd className="m-0 mt-1 text-[15px] leading-[1.4] text-ink-2">{d}</dd></div>)}
        </dl>
      </div>
    </section>
  );
}
