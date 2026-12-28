/**
 * Footer - site footer (default export; no props): logo + tagline, Marketplace / Help / Legal link columns,
 * "BC residents only" note and copyright.
 */
import React from "react";
import { Link } from "react-router-dom";
import Logo from "../bidca/Logo";

const COLS = [
  ["Marketplace", [["/auctions", "Browse"], ["/create-listing", "Sell an item"], ["/verification", "Get ID checked"]]],
  ["Help", [["/how-it-works", "How it works"], ["/safety", "Safety tips"], ["/contact", "Contact us"]]],
  ["Legal", [["/terms", "Terms of service"], ["/privacy", "Privacy policy"]]],
];

export default function Footer() {
  return (
    <footer className="mt-auto border-t border-line bg-bar" data-testid="footer">
      <div className="flex wrap flex-wrap justify-between gap-10 pb-8 pt-12">
        <div className="max-w-[300px]">
          <Logo height={34} />
          <p className="mt-4 text-[16px] leading-[1.5] text-ink-2">The auction marketplace for British Columbia residents.</p>
        </div>
        <div className="flex flex-wrap gap-x-14 gap-y-8 text-[16px]">
          {COLS.map(([title, links]) => (
            <div key={title} className="flex flex-col gap-2.5">
              <strong className="type-small">{title}</strong>
              {links.map(([to, label]) => (
                <Link key={to} to={to} className="text-ink-2 decoration-1 underline-offset-4 hover:text-ink hover:underline">{label}</Link>
              ))}
            </div>
          ))}
        </div>
      </div>
      <div className="flex wrap flex-wrap justify-between gap-3 pb-8 pt-5 text-[14px] text-ink-3">
        <span>© 2026 BidCa.ca · BC residents only</span>
        <span>Built by <a href="https://www.clsidea.com" className="text-ink-2 underline hover:text-ink">CLS Idea</a></span>
      </div>
    </footer>
  );
}
