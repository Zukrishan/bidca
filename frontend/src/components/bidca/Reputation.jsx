/**
 * Reputation - ratings and badges, one place.
 * Ratings are stored as positive / neutral / negative and shown as green "Completed", yellow "Disputed" and
 * red "Didn't complete". Colour is always paired with an icon and text.
 * Exports: RATINGS, RatingMark({ rating }), VerifiedBadge, IdCheckedBadge, TierBadge({ tier }),
 *          TrustBadges({ verified, idChecked, tiers }), ExchangeLabels (value -> label).
 */
import React from "react";
import { BadgeCheck, CircleCheck, CircleX, IdCard, TriangleAlert, Trophy, Zap } from "lucide-react";

export const RATINGS = {
  positive: { colour: "Green", label: "Completed", hint: "The exchange went well.", Icon: CircleCheck, tone: "bg-ok-bg text-ok-fg", text: "text-ok-fg" },
  neutral: { colour: "Yellow", label: "Disputed", hint: "There was a problem or a disagreement.", Icon: TriangleAlert, tone: "bg-warn-bg text-warn-fg", text: "text-warn-fg" },
  negative: { colour: "Red", label: "Didn't complete", hint: "The exchange never happened.", Icon: CircleX, tone: "bg-bad-bg text-bad-fg", text: "text-bad-fg" },
};

export const ExchangeLabels = {
  cash_pickup: "Cash on pickup",
  etransfer: "Interac e-Transfer",
  meet_public: "Meet in a public place",
};

const pill = "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[13px] font-semibold leading-none";

export function RatingMark({ rating, className = "" }) {
  const r = RATINGS[rating];
  if (!r) return null;
  return (
    <span className={`${pill} ${r.tone} ${className}`} data-testid={`rating-${rating}`}>
      <r.Icon size={14} aria-hidden="true" />{r.label}
    </span>
  );
}

export function VerifiedBadge({ className = "" }) {
  return (
    <span className={`${pill} bg-ok-bg text-ok-fg ${className}`} data-testid="badge-verified" title="Completed 2 or more exchanges on BidCa">
      <BadgeCheck size={14} aria-hidden="true" />Verified
    </span>
  );
}

export function IdCheckedBadge({ className = "" }) {
  return (
    <span className={`${pill} bg-wash text-ink ${className}`} data-testid="badge-id-checked" title="Government ID checked by BidCa">
      <IdCard size={14} aria-hidden="true" />ID checked
    </span>
  );
}

const TIERS = {
  top_seller: { label: "Top Seller", Icon: Trophy, hint: "10 or more sales, 95% or more green" },
  power_bidder: { label: "Power Bidder", Icon: Zap, hint: "10 or more purchases, 95% or more green" },
};

export function TierBadge({ tier, className = "" }) {
  const t = TIERS[tier];
  if (!t) return null;
  return (
    <span className={`${pill} bg-ink text-white ${className}`} data-testid={`tier-${tier}`} title={t.hint}>
      <t.Icon size={14} aria-hidden="true" />{t.label}
    </span>
  );
}

export function TrustBadges({ verified, idChecked, tiers = [], className = "" }) {
  if (!verified && !idChecked && !tiers.length) return null;
  return (
    <span className={`inline-flex flex-wrap items-center gap-1.5 ${className}`}>
      {verified && <VerifiedBadge />}
      {idChecked && <IdCheckedBadge />}
      {tiers.map((t) => <TierBadge key={t} tier={t} />)}
    </span>
  );
}
