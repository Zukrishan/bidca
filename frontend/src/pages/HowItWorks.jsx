/** HowItWorks - HowItWorks.dc.html. Static content. */
import React from "react";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";

const BUY = [
  ["01", "Find something", "Browse by category or search. Save a search to hear about new matches."],
  ["02", "Set your max bid", "BidCa bids for you, one increment at a time, only as high as needed to keep you in front."],
  ["03", "Or skip the wait", "Use Buy It Now when it is offered, make an offer, or schedule a snipe for the final seconds."],
  ["04", "Win, arrange, collect", "Agree pickup or delivery with the seller and pay them directly. BidCa does not handle payment. Then rate the exchange."],
];
const SELL = [
  ["01", "List for free", "Add up to 10 photos, a starting bid, and optionally a reserve and Buy It Now price."],
  ["02", "Quick review", "An admin checks every new listing, usually the same day, before it goes live."],
  ["03", "Watch the bids", "Answer offers, edit details, and end early if there are no bids yet."],
  ["04", "Hand it over", "The highest bid at the end wins. You both get each other’s contact details."],
];
const FAQ = [
  ["Who can use BidCa?", "Anyone who is 19 or older and lives in British Columbia. You need a BC postal code to register, and you confirm your email address before you can bid or sell."],
  ["What does it cost?", "Nothing right now. There are no listing fees and no final value fees."],
  ["Does BidCa handle payment?", "No. BidCa is a listing and matching service. We do not process payments, hold money or act as escrow. The buyer and seller arrange payment and pickup or shipping directly, and each exchange is an agreement between the two of them."],
  ["What is a reserve price?", "The lowest price a seller will accept. It stays hidden; buyers only see whether it has been met. If it is not met, the item does not sell."],
  ["How does sniping work?", "Schedule a bid and BidCa places it a few seconds before the auction closes, so nobody has time to respond."],
  ["Why do sellers need ID verification?", "A government ID and selfie are checked by an admin before you can sell, which helps keep buyers safe."],
];
const EXAMPLE = [
  ["$1,800", "L***l bids with a max of $2,400. The price shows the starting bid, $1,800.", false],
  ["$2,384", "Others bid in. BidCa raises L***l's bid automatically, up to the $2,400 max.", false],
  ["$2,571", "O***n's max is higher, so O***n leads. L***l gets an outbid alert right away.", true],
];

function Steps({ title, steps, tinted }) {
  return (
    <div className={`rounded-3xl border border-line p-6 sm:p-9 ${tinted ? "bg-surface" : "bg-white"}`}>
      <h2 className="mb-6 font-display text-[28px] font-bold tracking-[-0.02em]">{title}</h2>
      {steps.map(([n, t, d]) => (
        <div key={n} className={`flex gap-[18px] border-t py-[18px] ${tinted ? "border-line" : "border-[#f0f0f0]"}`}>
          <span className="w-6 flex-none font-mono text-sm text-red">{n}</span>
          <div>
            <h3 className="m-0 text-[17px] font-semibold">{t}</h3>
            <p className="mt-1.5 leading-relaxed text-ink-2">{d}</p>
          </div>
        </div>
      ))}
    </div>
  );
}

export default function HowItWorks() {
  return (
    <div className="flex min-h-screen flex-col bg-white font-sans text-ink">
      <Navbar />
      <main className="flex-1" data-testid="how-it-works">
        <section className="mx-auto max-w-[1280px] px-5 pb-12 pt-12 sm:px-8 md:pt-[72px]">
          <p className="mb-4 text-[13px] font-semibold uppercase tracking-[0.14em] text-red">How it works</p>
          <h1 className="m-0 max-w-[820px] font-display text-[40px] font-extrabold leading-[1.02] tracking-[-0.035em] md:text-[56px]">Auctions, without the guesswork.</h1>
          <p className="mt-5 max-w-[640px] text-lg leading-relaxed text-ink-2 md:text-[19px]">Everything you need to know about bidding, winning and selling on BidCa, in two minutes.</p>
        </section>
        <section className="mx-auto grid max-w-[1280px] gap-6 px-5 pb-16 sm:px-8 md:grid-cols-2">
          <Steps title="For buyers" steps={BUY} />
          <Steps title="For sellers" steps={SELL} tinted />
        </section>
        <section className="mx-auto max-w-[1280px] px-5 pb-[72px] sm:px-8">
          <h2 className="mb-2 font-display text-[28px] font-bold tracking-[-0.02em]">Proxy bidding, by example</h2>
          <p className="mb-6 text-ink-2">Fender Stratocaster, starting at $1,800 with $250 steps.</p>
          <div className="grid border-t border-ink md:grid-cols-3">
            {EXAMPLE.map(([amt, text, hot]) => (
              <div key={amt} className="pb-2 pr-6 pt-6">
                <div className={`font-mono text-[28px] font-semibold ${hot ? "text-red-text" : ""}`}>{amt}</div>
                <p className="mt-2 leading-relaxed text-ink-2">{text}</p>
              </div>
            ))}
          </div>
        </section>
        <section className="mx-auto max-w-[1280px] px-5 pb-[72px] sm:px-8">
          <h2 className="mb-5 font-display text-[28px] font-bold tracking-[-0.02em]">Questions</h2>
          {FAQ.map(([q, a]) => (
            <details key={q} className="group border-t border-line py-[18px]">
              <summary className="cursor-pointer text-[17px] font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-ink">{q}</summary>
              <p className="mt-2.5 max-w-[760px] leading-relaxed text-ink-2">{a}</p>
            </details>
          ))}
        </section>
      </main>
      <Footer />
    </div>
  );
}
