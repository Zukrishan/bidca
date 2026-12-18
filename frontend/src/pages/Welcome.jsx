/** Welcome - the short orientation shown right after sign-up (client spec section 2, "Platform Orientation"). */
import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { Gavel, Handshake, ShieldAlert, Star, Scale } from "lucide-react";
import { useAuth, API, formatApiErrorDetail } from "../App";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";
import AvatarUploader from "../components/bidca/AvatarUploader";
import PreferredExchangePicker from "../components/bidca/PreferredExchangePicker";

const CARDS = [
  {
    icon: Gavel, title: "How auctions work here",
    points: [
      "Set the most you will pay. BidCa bids for you, one step at a time, only as high as needed.",
      "When an auction ends, the top bidder wins. You can also use Buy It Now or make an offer when a seller allows it.",
      "There is no payment on BidCa. The buyer and seller agree how to pay and hand over the item between themselves.",
    ],
  },
  {
    icon: Handshake, title: "What we expect from everyone",
    points: [
      "Buyers: only bid if you mean to buy. Reply to the seller promptly and complete the exchange.",
      "Sellers: describe the item honestly, with real photos, and hand over what you listed.",
      "Both: be polite, meet in safe places and follow the rules below.",
    ],
  },
  {
    icon: Star, title: "Ratings and disputes",
    points: [
      "After an exchange, both sides rate each other: green for a good exchange, yellow if there was a dispute, red if it did not happen.",
      "If something is wrong with a listing or a person, use Report. BidCa staff review reports.",
      "Sort out payment and handover problems with the other person first. BidCa can remove listings and accounts, but cannot refund or recover money.",
    ],
  },
];

const RULES = [
  "You must be 19 or older and live in British Columbia.",
  "One account per person. Keep your sign-in details private.",
  "List only items you own and can hand over. Prohibited, stolen and counterfeit items are removed.",
  "A bid is a promise to buy if you win.",
];

export default function Welcome() {
  const { user, refreshUser } = useAuth();
  const navigate = useNavigate();
  const [exchange, setExchange] = useState([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (user) setExchange(user.preferred_exchange || []);
  }, [user]);

  const finish = async () => {
    setBusy(true);
    try {
      const same = JSON.stringify(exchange) === JSON.stringify(user?.preferred_exchange || []);
      if (!same) await axios.put(`${API}/users/me`, { preferred_exchange: exchange });
      await axios.post(`${API}/account/onboarding-complete`);
      await refreshUser();
      navigate("/auctions", { replace: true });
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Something went wrong. Try again.");
      setBusy(false);
    }
  };

  const first = (user?.display_name || user?.full_name || "").split(/\s+/)[0];

  return (
    <div className="flex min-h-screen flex-col bg-white font-sans text-ink">
      <Navbar />
      <main className="flex-1" data-testid="welcome-page">
        <div className="mx-auto max-w-[960px] px-5 pb-16 pt-10 sm:px-8 md:pt-14">
          <p className="mb-3 text-[13px] font-semibold uppercase tracking-[0.14em] text-red">Welcome</p>
          <h1 className="m-0 font-display text-[34px] font-extrabold leading-[1.05] tracking-[-0.035em] md:text-5xl">
            {first ? `Welcome to BidCa, ${first}.` : "Welcome to BidCa."}
          </h1>
          <p className="mt-4 max-w-[640px] text-lg leading-relaxed text-ink-2">
            Here is how BidCa works, in a minute. Then you can start browsing.
          </p>

          <section aria-labelledby="not-a-party" data-testid="welcome-legal"
            className="mt-8 flex gap-4 rounded-2xl border border-ink bg-surface p-5 sm:p-6">
            <ShieldAlert className="mt-0.5 h-6 w-6 flex-none" strokeWidth={1.75} aria-hidden="true" />
            <div>
              <h2 id="not-a-party" className="m-0 text-lg font-bold">BidCa is a listing and matching service</h2>
              <p className="mt-2 leading-relaxed text-ink-2">
                We help buyers and sellers in BC find each other. BidCa is not a party to any sale, does not process payments
                and does not hold money or act as an escrow service. Each exchange is an agreement between the buyer and the seller.
              </p>
            </div>
          </section>

          <div className="mt-6 grid gap-5 md:grid-cols-3">
            {CARDS.map(({ icon: Icon, title, points }) => (
              <section key={title} className="rounded-2xl border border-line p-5 sm:p-6">
                <Icon className="h-6 w-6 text-red" strokeWidth={1.75} aria-hidden="true" />
                <h2 className="mb-3 mt-3 text-[17px] font-bold">{title}</h2>
                <ul className="m-0 flex list-disc flex-col gap-2.5 pl-5 text-[15px] leading-relaxed text-ink-2">
                  {points.map((p) => <li key={p}>{p}</li>)}
                </ul>
              </section>
            ))}
          </div>

          <section className="mt-6 rounded-2xl border border-line p-5 sm:p-6">
            <div className="flex items-center gap-3">
              <Scale className="h-6 w-6 text-red" strokeWidth={1.75} aria-hidden="true" />
              <h2 className="m-0 text-[17px] font-bold">House rules</h2>
            </div>
            <ul className="mb-3 mt-3 flex list-disc flex-col gap-2 pl-5 text-[15px] leading-relaxed text-ink-2">
              {RULES.map((r) => <li key={r}>{r}</li>)}
            </ul>
            <p className="m-0 text-sm text-ink-3">
              Read the full <Link to="/terms" className="underline">Terms</Link> and <Link to="/privacy" className="underline">Privacy Policy</Link>,
              or the <Link to="/safety" className="underline">safety tips</Link>.
            </p>
          </section>

          <section className="mt-6 rounded-2xl border border-line p-5 sm:p-6" aria-labelledby="optional-setup">
            <h2 id="optional-setup" className="m-0 text-[17px] font-bold">Two optional things</h2>
            <p className="mb-5 mt-1.5 text-sm text-ink-3">You can skip both and change them any time in Settings.</p>
            <div className="grid gap-8 md:grid-cols-2">
              <div>
                <h3 className="mb-3 text-sm font-semibold">Profile picture</h3>
                <AvatarUploader compact />
                <p className="mt-2 text-[13px] text-ink-3">If you skip this, your initials are shown.</p>
              </div>
              <PreferredExchangePicker value={exchange} onChange={setExchange} />
            </div>
          </section>

          <div className="mt-8 flex flex-wrap items-center gap-4">
            <button type="button" onClick={finish} disabled={busy} data-testid="welcome-done"
              className="inline-flex h-[50px] items-center justify-center rounded-full bg-red px-8 text-base font-semibold text-white hover:bg-red-text disabled:opacity-50">
              {busy ? "One moment..." : "Got it, take me to BidCa"}
            </button>
            {user && user.email_verified === false && (
              <p className="m-0 text-sm text-ink-2">Remember to confirm your email. We sent you a link.</p>
            )}
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}
