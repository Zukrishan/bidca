import React, { useState, useEffect, useCallback, useMemo } from "react";
import axios from "axios";
import { API } from "../App";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";
import Section from "../components/bidca/Section";
import BidSlider from "../components/bidca/BidSlider";
import LiveStrip from "../components/bidca/LiveStrip";
import RedHero from "../components/bidca/RedHero";
import LiveStage from "../components/bidca/LiveStage";
import { InlineError } from "../components/bidca/HomeParts";
import { LotMosaic, SellBand } from "../components/bidca/HomeSections";
import useLiveBids from "../hooks/useLiveBids";
import { CATEGORY_PHOTOS } from "../lib/photos";

const STAGE = 5;
const TILES = 8;
const EMPTY = [];
const isFixed = (l) => l.listing_type === "fixed_price";

function useFetch(url) {
  const [state, setState] = useState({ data: null, loading: true, error: false });
  const load = useCallback(() => {
    setState((s) => ({ ...s, loading: true, error: false }));
    axios.get(`${API}${url}`)
      .then((r) => setState({ data: r.data, loading: false, error: false }))
      .catch(() => setState((s) => ({ ...s, loading: false, error: true })));
  }, [url]);
  useEffect(() => { load(); }, [load]);
  return { ...state, reload: load };
}

export default function Home() {
  const live = useFetch("/listings?sort=ending_soonest&limit=48");
  const loaded = live.data?.listings || EMPTY;
  const total = live.data?.total || 0;

  // Auctions first, soonest to close, then fixed-price items: the stage takes the first five, the tiles carry on from there.
  const shown = useMemo(() => [...loaded.filter((l) => !isFixed(l)), ...loaded.filter(isFixed)].slice(0, STAGE + TILES), [loaded]);
  const lots = useLiveBids(shown, live.reload);
  const more = lots.slice(STAGE);
  const cities = useMemo(() => [...new Set(loaded.map((l) => l.city).filter(Boolean))].sort(), [loaded]);
  const categories = useMemo(() => [...new Set(loaded.map((l) => l.category).filter(Boolean))].sort(), [loaded]);

  return (
    <div className="min-h-screen bg-page text-ink" data-testid="home-page">
      <Navbar />
      <main>
        <RedHero lots={lots} cities={cities} categories={categories} loading={live.loading} />
        <LiveStrip />
        {live.error && !live.data && <div className="wrap pt-12"><InlineError message="Could not load the live lots." onRetry={live.reload} /></div>}
        <LiveStage lots={lots.slice(0, STAGE)} total={total} loading={live.loading || (live.error && !live.data)} />
        <BidSlider />
        {more.length > 0 && (
          <div className="wrap py-14 sm:py-20" data-testid="live-section">
            <Section title="More to bid on" to="/auctions" linkLabel={`See all ${total} lots`}><LotMosaic lots={more} /></Section>
          </div>
        )}
        <SellBand photo={CATEGORY_PHOTOS["Musical Instruments"]} />
      </main>
      <Footer />
    </div>
  );
}
