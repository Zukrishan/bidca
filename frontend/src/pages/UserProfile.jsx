import React, { useState, useEffect, useCallback } from "react";
import { useParams, Link } from "react-router-dom";
import axios from "axios";
import { Star, ThumbsUp, ThumbsDown, Minus } from "lucide-react";
import { API } from "../App";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";
import LotCard from "../components/bidca/LotCard";
import EmptyState from "../components/bidca/EmptyState";
import Spinner from "../components/bidca/Spinner";
import { formatDate, maskName } from "../lib/format";

import usePageTitle from "../hooks/usePageTitle";
const initials = (name = "") =>
  name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join("") || "U";

export default function UserProfile() {
  const { id } = useParams();
  const [profile, setProfile] = useState(null);
  usePageTitle(profile?.full_name ? `${profile.full_name} on BidCa` : undefined);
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

  const rated = (profile.total_ratings || 0) > 0;
  const first = (profile.full_name || "this seller").split(" ")[0];

  return shell(
    <>
      <section className="border-b border-line">
        <div className="mx-auto flex max-w-[1280px] flex-wrap items-center gap-6 px-5 pb-8 pt-10 sm:gap-8 sm:px-8 sm:pb-10 sm:pt-14">
          <span className="flex h-24 w-24 flex-none items-center justify-center rounded-full bg-ink font-display text-[32px] font-bold text-white sm:h-28 sm:w-28 sm:text-[38px]">
            {initials(profile.full_name)}
          </span>
          <div className="min-w-0 flex-1 basis-[260px]">
            <h1 className="m-0 font-display text-[32px] font-extrabold tracking-[-0.03em] sm:text-[44px]">{profile.full_name}</h1>
            <p className="mt-2 text-base text-ink-2">
              {profile.city}, BC{profile.member_since ? ` · Member since ${formatDate(profile.member_since)}` : ""}
            </p>
            <div className="mt-3.5 flex flex-wrap gap-2">
              <span className="rounded-full bg-wash px-3 py-1.5 text-[13px] font-semibold">
                {profile.verification_badge ? "ID verified" : "ID not yet verified"}
              </span>
              <span className="rounded-full bg-wash px-3 py-1.5 text-[13px] font-semibold">BC resident</span>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-x-8 sm:gap-x-10">
            <div>
              <div className="font-mono text-[26px] font-semibold tabular-nums sm:text-3xl">{rated ? `${Math.round(profile.positive_percentage ?? 100)}%` : "-"}</div>
              <div className="mt-0.5 text-[13px] text-ink-3">Positive</div>
            </div>
            <div>
              <div className="font-mono text-[26px] font-semibold tabular-nums sm:text-3xl">{profile.active_listings ?? listings.length}</div>
              <div className="mt-0.5 text-[13px] text-ink-3">Live listings</div>
            </div>
            <div>
              <div className="font-mono text-[26px] font-semibold tabular-nums sm:text-3xl">{profile.total_ratings || 0}</div>
              <div className="mt-0.5 text-[13px] text-ink-3">Ratings</div>
            </div>
          </div>
        </div>
      </section>

      <div className="mx-auto grid max-w-[1280px] items-start gap-10 px-5 pb-16 pt-8 sm:px-8 sm:pt-10 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)] lg:gap-12 lg:pb-[72px]">
        <section>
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
          <h2 className="m-0 mb-5 font-display text-2xl font-bold tracking-[-0.02em]">Feedback</h2>
          {feedback.length === 0 ? (
            <EmptyState icon={Star} title="No ratings yet" description={`Buyers can rate ${first} after a completed sale.`} />
          ) : (
            <ul className="m-0 list-none divide-y divide-line rounded-2xl border border-line p-0">
              {feedback.map((f) => (
                <li key={f._id} className="p-4">
                  <div className="flex items-center gap-2.5">
                    {f.rating === "positive" ? <ThumbsUp size={16} className="text-ok-fg" aria-label="Positive" />
                      : f.rating === "negative" ? <ThumbsDown size={16} className="text-bad-fg" aria-label="Negative" />
                      : <Minus size={16} className="text-ink-3" aria-label="Neutral" />}
                    <span className="text-sm font-semibold">{maskName(f.from_user_name)}</span>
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
