/** Safety - Safety.dc.html. Static content. */
import React from "react";
import { Link } from "react-router-dom";
import { MapPin, Search, Banknote, ShieldCheck, MessageSquare, TriangleAlert } from "lucide-react";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";

const TIPS = [
  [MapPin, "Meet in public", "Pick a busy, well-lit place. Many BC police stations have a marked exchange zone."],
  [Search, "Inspect before paying", "Check the item works and matches the listing before any money changes hands."],
  [Banknote, "Pay on handover", "Use cash or Interac e-Transfer at pickup. Never send a deposit to a stranger."],
  [ShieldCheck, "Prefer verified sellers", "Verified means the seller has completed at least 2 exchanges on BidCa. ID checked means an admin has checked their government ID."],
  [MessageSquare, "Keep it on BidCa", "Messages sent through BidCa help us resolve disputes. Be wary of anyone who pushes you off the site."],
  [TriangleAlert, "Too good to be true?", "A Rolex for $500 probably is not one. Ask for serial numbers and receipts on high-value items."],
];

export default function Safety() {
  return (
    <div className="flex min-h-screen flex-col bg-page font-sans text-ink">
      <Navbar />
      <main className="flex-1" data-testid="safety">
        <section className="mx-auto grid max-w-[1440px] items-end gap-6 px-5 pb-10 pt-12 sm:px-8 md:grid-cols-2 md:gap-14 md:pt-[72px]">
          <div>
            <p className="mb-4 text-[13px] font-semibold text-red-text">Safety</p>
            <h1 className="m-0 type-page">Trade safely, meet smart.</h1>
          </div>
          <p className="m-0 text-lg leading-relaxed text-ink-2">BidCa connects buyers and sellers across BC. Payment and handover happen between you, so a few habits go a long way.</p>
        </section>
        <section className="mx-auto grid max-w-[1440px] gap-5 px-5 pb-[72px] sm:grid-cols-2 sm:px-8 lg:grid-cols-3">
          {TIPS.map(([Icon, t, d]) => (
            <div key={t} className="rounded-lg border border-line p-7">
              <Icon size={28} strokeWidth={1.6} aria-hidden="true" />
              <h2 className="font-sans mb-2 mt-4 text-lg font-semibold">{t}</h2>
              <p className="m-0 leading-relaxed text-ink-2">{d}</p>
            </div>
          ))}
        </section>
        <section className="mx-auto mb-[72px] max-w-[1440px] px-5 sm:px-8">
          <div className="flex flex-wrap items-center justify-between gap-6 rounded-3xl bg-bad-bg px-6 py-9 sm:px-10">
            <div>
              <h2 className="m-0 type-section text-bad-fg">Something feel off?</h2>
              <p className="mt-2 text-bad-fg">Report a listing or user and an admin will look into it.</p>
            </div>
            <Link to="/contact" className="rounded-md bg-red-deep px-6 py-3.5 font-semibold text-white hover:bg-red">Report a problem</Link>
          </div>
        </section>
      </main>
      <Footer />
    </div>
  );
}
