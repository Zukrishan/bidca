/** Legal - Legal.dc.html. Prop doc = "terms" | "privacy". */
import React from "react";
import { Link } from "react-router-dom";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";

const DOCS = {
  terms: {
    title: "Terms of service",
    path: "/terms",
    sections: [
      ["1. Who can use BidCa", "You must be at least 19 and live in British Columbia. One account per person. Keep your sign-in details private."],
      ["2. Listing items", "Describe items honestly, including any faults. You must own what you list and be able to hand it over in BC. Sellers must complete ID verification before listing. Prohibited items will be removed."],
      ["3. Bidding", "A bid is a binding commitment to buy if you win. Proxy bids act on your behalf up to the maximum you set."],
      ["4. Completing a sale", "Buyers and sellers arrange payment and handover directly. BidCa does not process payments and is not a party to the sale."],
      ["5. Fees", "BidCa is currently free to use. We will give 30 days notice before introducing any fees."],
      ["6. Ending your account", "You may close your account at any time once you have no live listings or unpaid wins. We may suspend accounts that break these terms."],
    ],
  },
  privacy: {
    title: "Privacy policy",
    path: "/privacy",
    sections: [
      ["1. What we collect", "Your name, email, city and postal code, your bids and listings, and, for sellers, the ID and selfie you submit for verification."],
      ["2. How we use it", "To run auctions, send the notifications you ask for, review listings and verifications, and keep the site safe."],
      ["3. What others see", "Bidder names are masked on public pages. When a sale completes, the buyer and seller see each other's contact details so they can arrange handover."],
      ["4. Verification documents", "ID and selfie images are stored privately and are visible only to you and BidCa administrators reviewing your request."],
      ["5. Sharing", "We do not sell your personal information. We share it only with service providers that help us run BidCa, or when the law requires it."],
      ["6. Your choices", "You can update your details and email preferences in Settings, and delete your account at any time. Contact support@bidca.ca with any privacy question."],
    ],
  },
};

const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");

export default function Legal({ doc = "terms" }) {
  const current = DOCS[doc] || DOCS.terms;
  return (
    <div className="flex min-h-screen flex-col bg-white font-sans text-ink">
      <Navbar />
      <main className="flex-1" data-testid={`legal-${doc}`}>
        <div className="mx-auto grid max-w-[1280px] items-start gap-8 px-5 pb-[72px] pt-10 sm:px-8 md:pt-16 lg:grid-cols-[240px_minmax(0,1fr)] lg:gap-16">
          <nav aria-label="Legal" className="flex flex-col gap-1 text-[15px] lg:sticky lg:top-6">
            <div className="flex gap-1 lg:flex-col">
              {Object.entries(DOCS).map(([key, d]) => {
                const on = key === doc;
                return (
                  <Link
                    key={key}
                    to={d.path}
                    aria-current={on ? "page" : undefined}
                    className={`rounded-[10px] px-3.5 py-2.5 ${on ? "bg-wash font-semibold" : "hover:bg-surface"}`}
                  >
                    {d.title}
                  </Link>
                );
              })}
            </div>
            <div className="mt-5 hidden px-3.5 text-xs uppercase tracking-[0.12em] text-ink-3 lg:block">On this page</div>
            <div className="hidden flex-col lg:flex">
              {current.sections.map(([h]) => (
                <a key={h} href={`#${slug(h)}`} className="px-3.5 py-1.5 text-sm text-ink-2 hover:text-ink">{h}</a>
              ))}
            </div>
          </nav>
          <article className="max-w-[720px]">
            <p className="mb-4 text-[13px] font-semibold uppercase tracking-[0.14em] text-red">Legal</p>
            <h1 className="m-0 font-display text-[36px] font-extrabold leading-[1.02] tracking-[-0.035em] md:text-5xl">{current.title}</h1>
            <p className="mt-3.5 text-ink-3">Last updated December 14, 2026</p>
            {current.sections.map(([h, p]) => (
              <section key={h} id={slug(h)} className="mt-9 scroll-mt-6">
                <h2 className="mb-2.5 font-display text-[22px] font-bold tracking-[-0.02em]">{h}</h2>
                <p className="m-0 text-base leading-[1.7] text-[#333]">{p}</p>
              </section>
            ))}
            <p className="mt-10 rounded-[14px] bg-warn-bg px-5 py-4 text-sm text-warn-fg" role="note" data-testid="legal-placeholder-notice">
              Placeholder terms &mdash; to be reviewed by a lawyer before launch. This text is for layout and may change.
            </p>
          </article>
        </div>
      </main>
      <Footer />
    </div>
  );
}
