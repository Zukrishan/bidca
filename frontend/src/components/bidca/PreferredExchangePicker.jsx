/**
 * PreferredExchangePicker - checkboxes for how the user likes to hand over and pay (BidCa does not handle payment).
 * Props: value (array of "cash_pickup" | "etransfer" | "meet_public"), onChange (next array).
 */
import React from "react";

export const EXCHANGE_OPTIONS = [
  ["cash_pickup", "Cash on pickup"],
  ["etransfer", "Interac e-Transfer"],
  ["meet_public", "Meet in a public place"],
];

export default function PreferredExchangePicker({ value = [], onChange }) {
  const toggle = (key) => onChange(value.includes(key) ? value.filter((k) => k !== key) : [...value, key]);
  return (
    <fieldset className="m-0 border-0 p-0" data-testid="exchange-picker">
      <legend className="mb-2 text-sm font-semibold text-ink">Preferred ways to exchange</legend>
      <div className="flex flex-col gap-2.5 text-[15px]">
        {EXCHANGE_OPTIONS.map(([key, label]) => (
          <label key={key} className="flex items-center gap-3">
            <input type="checkbox" checked={value.includes(key)} onChange={() => toggle(key)}
              className="h-[18px] w-[18px] accent-ink" data-testid={`exchange-${key}`} />
            {label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
