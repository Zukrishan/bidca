import React, { useState, useEffect, useCallback } from "react";
import { useParams, Link } from "react-router-dom";
import axios from "axios";
import { Star, Handshake } from "lucide-react";
import { API } from "../App";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";
import LotCard from "../components/bidca/LotCard";
import EmptyState from "../components/bidca/EmptyState";
import Spinner from "../components/bidca/Spinner";
import { RATINGS, RatingMark, VerifiedBadge, IdCheckedBadge, TierBadge, ExchangeLabels } from "../components/bidca/Reputation";
import { formatDate } from "../lib/format";

import usePageTitle from "../hooks/usePageTitle";
const initials = (name = "") =>
  name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join("") || "U";

function Avatar({ url, name }) {
  const [broken, setBroken] = useState(false);
  const box = "h-24 w-24 flex-none rounded-full sm:h-28 sm:w-28";
  if (url && !broken) {
    return <img src={url} alt={`${name}'s profile picture`} onError={() => setBroken(true)} className={`${box} object-cover`} data-testid="profile-avatar" />;
  }
  return (
    <span role="img" aria-label={`${name}'s default avatar`} data-testid="profile-avatar" className={`${box} flex items-center justify-center bg-ink font-display text-[32px] font-bold text-white sm:text-[38px]`}>
      {initials(name)}
    </span>
  );
}

export default function UserProfile() {
  const { id } = useParams();
  const [profile, setProfile] = useState(null);
  usePageTitle(profile?.display_name ? `${profile.display_name} on BidCa` : undefined);
  const [feedback, setFeedback] = useState([]);
  const [listings, setListings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    setNotFound(false);
    try {
      const { data } = await axios.get(`${API}/users/${id}/profile`);
      setProfile(data);
    } catch (e) {
      if (e.response?.status === 404) setNotFound(true);
      else setError("Could not load this profile.");
      setLoading(false);
      return;
    }
    const [f, l] = await Promise.all([
      axios.get(`${API}/users/${id}/feedback`).catch(() => ({ data: {} })),
      axios.get(`${API}/listings`, { params: { seller_id: id, limit: 48 } }).catch(() => ({ data: {} })),
    ]);
    setFeedback(f.data.feedback || []);
    // Guard: only show this seller's listings even if the API ignores seller_id
    setListings((l.data.listings || []).filter((x) => x.seller_id === id).map((x) => ({ ...x, id: x._id || x.id })));
    setLoading(false);
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const shell = (children) => (
    <div className="flex min-h-screen flex-col bg-white">
      <Navbar />
      <main className="flex-1">{children}</main>
      <Footer />
    </div>
  );

  if (loading) return shell(<div className="flex justify-center py-32"><Spinner size={28} /></div>);
  if (notFound || error || !profile)
    return shell(
      <div className="mx-auto max-w-[1280px] px-5 py-20 sm:px-8">
        <EmptyState title={notFound ? "User not found" : "Something went wrong"}
          description={notFound ? "This profile doesn't exist or has been removed." : error}
          action={notFound ? <Link to="/browse" className="font-semibold underline">Browse listings</Link>
            : <button type="button" onClick={load} className="font-semibold underline">Try again</button>} />
      </div>
    );

  const name = profile.display_name || profile.full_name || "BidCa member";
  const r = profile.ratings || { green: 0, yellow: 0, red: 0, total_ratings: 0, green_percentage: null };
  const rated = r.total_ratings > 0;
  const first = name.split(" ")[0];
  const exchange = (profile.preferred_exchange || []).filter((k) => ExchangeLabels[k]);

  return shell(
    <>
      <section className="border-b border-line">
        <div className="mx-auto flex max-w-[1280px] flex-wrap items-center gap-6 px-5 pb-8 pt-10 sm:gap-8 sm:px-8 sm:pb-10 sm:pt-14">
          <Avatar url={profile.avatar_url} name={name} />
          <div className="min-w-0 flex-1 basis-[260px]">
            <h1 className="m-0 font-display text-[32px] font-extrabold tracking-[-0.03em] sm:text-[44px]">{name}</h1>
            <p className="mt-2 text-base text-ink-2">
              {profile.city}, BC{profile.member_since ? ` · Member since ${formatDate(profile.member_since)}` : ""}
            </p>
            <div className="mt-3.5 flex flex-wrap gap-2" data-testid="profile-badges">
              {profile.verified && <VerifiedBadge />}
              {profile.id_checked && <IdCheckedBadge />}
              {(profile.tiers || []).map((t) => <TierBadge key={t} tier={t} />)}
              {!profile.verified && !profile.id_checked && !(profile.tiers || []).length && (
                <span className="text-[13px] text-ink-3">No badges yet. Verified is earned after 2 completed exchanges.</span>
              )}
            </div>
          </div>
          <div className="grid grid-cols-3 gap-x-8 sm:gap-x-10">
            <div>
              <div className="font-mono text-[26px] font-semibold tabular-nums sm:text-3xl">{rated ? `${Math.round(r.green_percentage ?? 0)}%` : "-"}</div>
              <div className="mt-0.5 text-[13px] text-ink-3">Green</div>
            </div>
            <div>
              <div className="font-mono text-[26px] font-semibold tabular-nums sm:text-3xl">{profile.active_listings ?? listings.length}</div>
              <div className="mt-0.5 text-[13px] text-ink-3">Live listings</div>
            </div>
            <div>
              <div className="font-mono text-[26px] font-semibold tabular-nums sm:text-3xl">{r.total_ratings}</div>
              <div className="mt-0.5 text-[13px] text-ink-3">Ratings</div>
            </div>
          </div>
        </div>
      </section>

      <div className="mx-auto grid max-w-[1280px] items-start gap-10 px-5 pb-16 pt-8 sm:px-8 sm:pt-10 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)] lg:gap-12 lg:pb-[72px]">
        <section>
          {exchange.length > 0 && (
            <div className="mb-8 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-2xl bg-surface px-5 py-4" data-testid="profile-exchange">
              <Handshake size={18} className="flex-none text-ink-2" aria-hidden="true" />
              <span className="text-sm font-semibold">{first} prefers:</span>
              {exchange.map((k) => <span key={k} className="rounded-full bg-white px-3 py-1 text-[13px] font-semibold ring-1 ring-line">{ExchangeLabels[k]}</span>)}
            </div>
          )}
          <h2 className="m-0 mb-5 font-display text-2xl font-bold tracking-[-0.02em]">Live listings</h2>
          {listings.length === 0 ? (
            <EmptyState title="No live listings" description={`${first} has nothing for sale right now.`} />
          ) : (
            <div className="grid grid-cols-1 gap-6 min-[520px]:grid-cols-2 xl:grid-cols-3">
              {listings.map((l) => <LotCard key={l.id} listing={l} />)}
            </div>
          )}
        </section>

        <section>
          <h2 className="m-0 mb-5 font-display text-2xl font-bold tracking-[-0.02em]">Ratings</h2>
          {rated && (
            <dl className="m-0 mb-4 grid grid-cols-3 gap-2" data-testid="rating-summary">
              {["positive", "neutral", "negative"].map((k) => {
                const n = { positive: r.green, neutral: r.yellow, negative: r.red }[k];
                const x = RATINGS[k];
                return (
                  <div key={k} className={`rounded-xl px-3 py-2.5 ${x.tone}`}>
                    <dt className="flex items-center gap-1.5 text-xs font-semibold"><x.Icon size={14} aria-hidden="true" />{x.label}</dt>
                    <dd className="m-0 mt-1 font-mono text-xl font-semibold tabular-nums" data-testid={`count-${k}`}>{n}<span className="ml-1 text-xs font-normal">{Math.round((n * 100) / r.total_ratings)}%</span></dd>
                  </div>
                );
              })}
            </dl>
          )}
          {feedback.length === 0 ? (
            <EmptyState icon={Star} title="No ratings yet" description={`${first} gets rated after each exchange.`} />
          ) : (
            <ul className="m-0 list-none divide-y divide-line rounded-2xl border border-line p-0">
              {feedback.map((f) => (
                <li key={f._id} className="p-4" data-testid="profile-rating">
                  <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5">
                    <RatingMark rating={f.rating} />
                    <span className="text-sm font-semibold">{f.from_user_public_name || "BidCa member"}</span>
                    <span className="ml-auto text-xs text-ink-3">{formatDate(f.created_at)}</span>
                  </div>
                  {f.comment && <p className="mt-2 text-sm leading-relaxed text-ink-2">{f.comment}</p>}
                </li>
              ))}
            </ul>
          )}
          <Link to="/contact" className="mt-5 inline-block text-[13px] text-ink-3 underline">Report this user</Link>
        </section>
      </div>
    </>
  );
}
