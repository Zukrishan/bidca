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
      ["1. Who can use BidCa", "You must be at least 19 years old (the age of majority in British Columbia) and live in British Columbia. You confirm your age when you sign up. One account per person. You must confirm your email address before you can bid or sell. Keep your sign-in details private."],
      ["2. What BidCa is", "BidCa is a listing and matching service only. We help buyers and sellers in British Columbia find each other. BidCa is not a party to any sale or exchange between users, is not a payment processor, and does not hold money or offer escrow or buyer protection."],
      ["3. Listing items", "Describe items honestly, including any faults. You must own what you list and be able to hand it over in BC. Sellers must complete ID verification before listing. Prohibited items will be removed."],
      ["4. Bidding", "A bid is a binding commitment to buy if you win. Proxy bids act on your behalf up to the maximum you set."],
      ["5. Completing a sale", "Buyers and sellers arrange payment and handover directly with each other. BidCa does not process payments, take payment or hold funds. Agree how you will pay and meet before you hand anything over, and use the safety tips on our Safety page."],
      ["6. Disputes", "BidCa is not liable for disputes between users about an exchange or payment, including the condition of an item, items not handed over, and money not paid. Work it out with the other person first. Ratings and the Report button help other users and our staff see what happened, but BidCa cannot refund, recover or guarantee any payment."],
      ["7. Fees", "BidCa is currently free to use. We will give 30 days notice before introducing any fees."],
      ["8. Ending your account", "You may close your account at any time once you have no live listings or unpaid wins. We may suspend accounts that break these terms."],
    ],
  },
  privacy: {
    title: "Privacy policy",
    path: "/privacy",
    sections: [
      ["1. What we collect and why", "We collect your name, email address, city and postal code so we can run your account and keep BidCa limited to British Columbia. We collect the photos you add to listings and an optional profile picture so others can see what is for sale and who they are dealing with. We collect your bids, listings and ratings to run auctions. If you want to sell, we also collect the government ID and selfie you submit so staff can verify you. We record when you confirmed you are 19 or older and accepted our terms."],
      ["2. Your consent", "We collect, use and share your personal information only for the reasons above, with your consent. You give it when you create your account and accept these terms. You can withdraw consent by deleting your account. Some features, such as selling, cannot work without the information they need."],
      ["3. What others see", "Other users see your display name (or your full name if you have not set one), your city, your profile picture and your ratings. Bidder names are masked on public pages. When a sale completes, the buyer and seller can contact each other to arrange handover."],
      ["4. Verification documents", "ID and selfie images are stored privately and are visible only to you and BidCa administrators reviewing your request."],
      ["5. Sharing", "We do not sell your personal information. We share it only with service providers that help us run BidCa, such as email delivery and hosting, or when the law requires it. BidCa does not process payments, so we hold no payment card or bank details."],
      ["6. Keeping and destroying your data", "We keep your information while your account is open. When you delete your account we remove your personal details, profile picture and ID documents. We destroy personal information when we no longer need it for the reasons above or to meet a legal duty."],
      ["7. Your rights", <>You have the right to see the personal information we hold about you. Use <Link to="/settings#your-data" className="underline">Download my data</Link> in Settings to get a copy. You can correct your details in Settings, and you can <Link to="/settings#delete-account" className="underline">delete your account</Link> at any time. This follows British Columbia's Personal Information Protection Act (PIPA).</>],
      ["8. Questions", "Contact support@bidca.ca with any privacy question or complaint."],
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
            <p className="mt-3.5 text-ink-3">Last updated December 18, 2026</p>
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
