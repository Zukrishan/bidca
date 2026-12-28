/**
 * StageHero - landing style "On stage": the live stage as the first screen, dark in both themes, with search in red below it.
 * Props: lots (first five, live), total, cities, categories, loading.
 */
import React from "react";
import HeroSearch, { CategoryLinks } from "./HeroSearch";
import LiveStage from "./LiveStage";

export default function StageHero({ lots, total, cities, categories, loading }) {
  return (
    <div data-testid="hero" data-landing="stage">
      <div className="dark bg-page text-ink"><LiveStage first lots={lots} total={total} loading={loading} /></div>
      <section className="bg-hero text-white">
        <div className="wrap grid gap-x-12 gap-y-4 py-8 lg:grid-cols-[auto_minmax(0,1fr)] lg:items-start">
          <h2 className="type-section m-0 lg:pt-3">What are you after?</h2>
          <div><HeroSearch cities={cities} /><CategoryLinks categories={categories} /></div>
        </div>
      </section>
    </div>
  );
}
