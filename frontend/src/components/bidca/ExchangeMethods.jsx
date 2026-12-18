/**
 * Exchange methods - how buyer and seller hand over the item and the money. BidCa never handles payment.
 * Exports:
 *  - EXCHANGE_OPTIONS: [{ value, label, hint }] in display order
 *  - exchangeLabel(value): human label (falls back to a readable form of old values)
 *  - ExchangeBlock({ methods }): the "How to exchange" block on the listing page
 *  - ExchangeCompact({ methods }): a one-line list for the purchase page
 */
import React from "react";
import { HandCoins, Landmark, MapPin } from "lucide-react";

export const EXCHANGE_OPTIONS = [
  { value: "cash_pickup", label: "Cash on pickup", hint: "The buyer pays in cash when they collect the item.", Icon: HandCoins },
  { value: "etransfer", label: "Interac e-Transfer", hint: "The buyer sends an e-Transfer directly to you.", Icon: Landmark },
  { value: "meet_public", label: "Meet in a public place", hint: "You hand over the item somewhere busy and well lit.", Icon: MapPin },
];

const BY_VALUE = Object.fromEntries(EXCHANGE_OPTIONS.map((o) => [o.value, o]));

export function exchangeLabel(value) {
  if (!value) return "";
  if (BY_VALUE[value]) return BY_VALUE[value].label;
  const text = String(value).replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function ExchangeBlock({ methods = [], isSeller = false }) {
  const list = (methods || []).filter((m) => BY_VALUE[m]);
  return (
    <section className="rounded-[20px] border border-[#e6e6e6] px-5 py-5 sm:px-6" aria-labelledby="exchange-heading" data-testid="exchange-block">
      <h2 id="exchange-heading" className="m-0 font-display text-lg font-bold tracking-[-0.01em]">How to exchange</h2>
      {list.length > 0 ? (
        <ul className="m-0 mt-3 flex list-none flex-col gap-3 p-0">
          {list.map((m) => {
            const { label, hint, Icon } = BY_VALUE[m];
            return (
              <li key={m} className="flex items-start gap-3.5" data-testid={`exchange-${m}`}>
                <Icon size={22} strokeWidth={1.6} className="mt-px shrink-0" aria-hidden="true" />
                <div><strong>{label}</strong>{!isSeller && <div className="mt-0.5 text-sm text-ink-3">{hint}</div>}</div>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="m-0 mt-3 text-sm text-ink-2">The seller hasn't listed an exchange method. Agree on one with them after the sale.</p>
      )}
      <p className="mb-0 mt-4 rounded-xl bg-surface p-3.5 text-[13px] leading-relaxed text-ink-2">
        BidCa doesn't handle payment. The buyer and seller arrange it directly, so agree how you'll exchange before you meet.
      </p>
    </section>
  );
}

export function ExchangeCompact({ methods = [] }) {
  const list = (methods || []).filter((m) => BY_VALUE[m]);
  if (!list.length) return null;
  return (
    <p className="m-0 text-sm text-ink-2" data-testid="exchange-compact">
      <span className="font-semibold text-ink">Seller accepts:</span> {list.map(exchangeLabel).join(", ")}
    </p>
  );
}
