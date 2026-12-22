import React, { useState, useEffect, useCallback } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { API } from "../App";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";
import LotCard from "../components/bidca/LotCard";
import Section from "../components/bidca/Section";
import EmptyState from "../components/bidca/EmptyState";
import { withId, GridSkeleton, InlineError } from "../components/bidca/HomeParts";
import { TrustStrip, Regions, LaunchPanel, Reveal } from "../components/bidca/HomeSections";
import BentoHero, { HERO_LOTS } from "../components/bidca/BentoHero";
import { CATEGORY_PHOTOS } from "../lib/photos";

const STEPS = [
  ["01", "List it in minutes", "Photos, a starting bid and an optional reserve or Buy It Now price. An admin reviews every listing before it goes live."],
  ["02", "Bid once, stay ahead", "Enter the most you'd pay. Proxy bidding raises your bid only as far as needed, and we tell you the moment you're outbid."],
  ["03", "Win and meet up", "When the timer ends the highest bid wins. You and the seller agree how to exchange and pay, then rate each other."],
];

function useFetch(url) {
  const [state, setState] = useState({ data: null, loading: true, error: false });
  const load = useCallback(() => {
    setState((s) => ({ ...s, loading: true, error: false }));
    axios.get(`${API}${url}`)
      .then((r) => setState({ data: r.data, loading: false, error: false }))
      .catch(() => setState({ data: null, loading: false, error: true }));
  }, [url]);
  useEffect(() => { load(); }, [load]);
  return { ...state, reload: load };
}

export default function Home() {
  const live = useFetch("/listings?sort=ending_soonest&limit=16");
  // "Ending soon": the live auctions closing first (however far off), after the ones already in the hero.
  const ending = live;
  const popular = useFetch("/listings?sort=most_bids&limit=6");
  const cats = useFetch("/categories");
  const kw = useFetch("/popular-keywords");
  const fixed = useFetch("/listings?listing_type=fixed_price&sort=newly_listed&limit=8");

  const categories = cats.data?.categories ? Object.entries(cats.data.categories) : [];
  const liveLots = live.data?.listings || [];
  const heroIds = new Set(liveLots.slice(0, HERO_LOTS).map((l) => l._id));
  const endingList = liveLots.filter((l) => l.listing_type !== "fixed_price" && !heroIds.has(l._id)).slice(0, 4);
  const popularList = popular.data?.listings || [];
  const fixedList = fixed.data?.listings || [];
  const nothingLive = !ending.loading && !popular.loading && !ending.error && !popular.error
    && endingList.length === 0 && popularList.length === 0;

  return (
    <div className="min-h-screen bg-white text-ink" data-testid="home-page">
      <Navbar />
      <main>
        <BentoHero
          lots={liveLots.slice(0, HERO_LOTS)}
          total={live.data?.total || 0}
          loading={live.loading}
          keywords={kw.data?.keywords || []}
        />
        <TrustStrip />

        <div className="mx-auto max-w-[1280px] px-5 pb-12 pt-14 sm:px-8 sm:pb-16 sm:pt-[72px]">
          <Section title="Shop by category" to="/auctions" linkLabel="All categories">
            {cats.error ? <InlineError onRetry={cats.reload} /> : (
              <div className="grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-line bg-line sm:grid-cols-[repeat(auto-fill,minmax(190px,1fr))]">
                {(cats.loading ? Array.from({ length: 12 }) : categories).map((c, i) =>
                  cats.loading ? (
                    <div key={i} className="min-h-[64px] bg-white p-5"><div className="h-4 w-2/3 animate-pulse rounded bg-wash" /></div>
                  ) : (
                    <Link key={c[0]} to={`/auctions?category=${encodeURIComponent(c[0])}`} className="group block min-h-[64px] bg-white text-ink hover:bg-surface hover:text-ink">
                      {CATEGORY_PHOTOS[c[0]] && (
                        <div className="aspect-[16/10] overflow-hidden bg-wash">
                          <img src={CATEGORY_PHOTOS[c[0]]} alt="" loading="lazy" className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.04]" />
                        </div>
                      )}
                      <div className="px-5 pb-[22px] pt-5">
                        <div className="text-base font-semibold">{c[0]}</div>
                        <div className="mt-1.5 text-[13px] leading-[1.4] text-ink-3">{c[1].slice(0, 3).join(", ")}</div>
                      </div>
                    </Link>
                  )
                )}
              </div>
            )}
          </Section>
        </div>

        {nothingLive ? (
          <div className="mx-auto max-w-[1280px] px-5 pb-12 sm:px-8 sm:pb-16">
            <LaunchPanel />
          </div>
        ) : (
          <>
          <div className="border-y border-[#efefed] bg-surface">
            <div className="mx-auto max-w-[1280px] px-5 py-12 sm:px-8 sm:py-14">
              <Section title="Ending soon" to="/auctions?sort=ending_soonest">
                {ending.error ? <InlineError onRetry={ending.reload} /> : ending.loading ? <GridSkeleton /> : endingList.length === 0 ? (
                  <EmptyState title="No other auctions running right now" description="Check back soon, or browse everything that is listed." action={<Link to="/auctions" className="rounded-full bg-ink px-5 py-2.5 text-sm font-semibold text-white hover:text-white">Browse auctions</Link>} />
                ) : (
                  <div className="grid grid-cols-2 gap-x-4 gap-y-8 sm:gap-6 lg:grid-cols-4">
                    {endingList.map((l) => <LotCard key={l._id} listing={withId(l)} />)}
                  </div>
                )}
              </Section>
            </div>
          </div>

          <div className="mx-auto max-w-[1280px] px-5 py-12 sm:px-8 sm:py-16">
            <Section title="Most bid this week" to="/auctions?sort=most_bids">
              {popular.error ? <InlineError onRetry={popular.reload} /> : popular.loading ? <GridSkeleton count={6} compact /> : popularList.length === 0 ? (
                <EmptyState title="No bidding activity yet" description="Be the first to place a bid." />
              ) : (
                <div className="grid gap-x-6 gap-y-8 md:grid-cols-2 xl:grid-cols-3">
                  {popularList.map((l) => <LotCard key={l._id} listing={withId(l)} variant="compact" />)}
                </div>
              )}
            </Section>
          </div>
          </>
        )}

        <div className="mx-auto max-w-[1280px] px-5 pb-12 sm:px-8 sm:pb-16">
          <Section title="Shop across BC" to="/auctions" linkLabel="All of BC">
            <Regions />
          </Section>
        </div>

        <section className="mx-auto max-w-[1280px] px-5 pb-16 sm:px-8 sm:pb-[72px]">
          <div className="grid border-t border-ink md:grid-cols-3">
            {STEPS.map(([n, t, d], i) => (
              <Reveal key={n} delay={i * 90} className="pr-7 pt-7">
                <div className="font-mono text-sm text-red">{n}</div>
                <h3 className="mb-2 mt-2.5 font-display text-[22px] font-bold">{t}</h3>
                <p className="m-0 leading-[1.55] text-ink-2">{d}</p>
              </Reveal>
            ))}
          </div>
        </section>

        {fixedList.length > 0 && (
          <div className="mx-auto max-w-[1280px] px-5 pb-16 sm:px-8 sm:pb-[72px]" data-testid="fixed-price-section">
            <Section title="Buy it now" to="/auctions?listing_type=fixed_price" linkLabel="All fixed-price items">
              <div className="grid grid-cols-2 gap-x-4 gap-y-8 sm:gap-6 lg:grid-cols-4">
                {fixedList.map((l) => <LotCard key={l._id} listing={withId(l)} />)}
              </div>
            </Section>
          </div>
        )}

        <section className="mx-auto mb-16 max-w-[1280px] px-5 sm:mb-[72px] sm:px-8">
          <div className="flex flex-wrap items-center justify-between gap-6 rounded-3xl bg-ink p-8 text-white sm:p-12">
            <div className="max-w-[560px]">
              <h2 className="m-0 font-display text-[28px] font-bold tracking-[-0.02em] sm:text-4xl">Got something worth bidding on?</h2>
              <p className="mt-3 text-[17px] leading-[1.55] text-[#bdbdbd]">Sell to buyers across BC. Finish 2 exchanges to earn the Verified badge, and check your ID to show an ID checked badge too.</p>
            </div>
            <Link to="/create-listing" className="rounded-full bg-red px-[30px] py-4 text-base font-semibold text-white hover:bg-red-text hover:text-white">Start selling</Link>
          </div>
        </section>
      </main>
      <Footer />
    </div>
  );
}
