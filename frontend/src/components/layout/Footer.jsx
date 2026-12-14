/**
 * Footer - site footer (default export; no props): logo + tagline, Marketplace / Help / Legal link columns,
 * "BC residents only" note and copyright.
 */
import React from "react";
import { Link } from "react-router-dom";
import Logo from "../bidca/Logo";

const COLS = [
  ["Marketplace", [["/auctions", "Browse"], ["/create-listing", "Sell an item"], ["/verification", "Get verified"]]],
  ["Help", [["/how-it-works", "How it works"], ["/safety", "Safety tips"], ["/contact", "Contact us"]]],
  ["Legal", [["/terms", "Terms of service"], ["/privacy", "Privacy policy"]]],
];

export default function Footer() {
  return (
    <footer className="mt-auto border-t border-line bg-white" data-testid="footer">
      <div className="mx-auto flex max-w-[1280px] flex-wrap justify-between gap-10 px-5 pb-8 pt-12 sm:px-8">
        <div className="max-w-[300px]">
          <Logo height={34} />
          <p className="mt-4 text-sm leading-[1.55] text-ink-3">The auction marketplace for British Columbia residents.</p>
        </div>
        <div className="flex flex-wrap gap-x-14 gap-y-8 text-sm">
          {COLS.map(([title, links]) => (
            <div key={title} className="flex flex-col gap-2.5">
              <strong className="text-[13px] font-semibold">{title}</strong>
              {links.map(([to, label]) => (
                <Link key={to} to={to} className="text-ink hover:text-red">{label}</Link>
              ))}
            </div>
          ))}
        </div>
      </div>
      <div className="mx-auto flex max-w-[1280px] flex-wrap justify-between gap-3 px-5 pb-8 pt-5 text-[13px] text-ink-3 sm:px-8">
        <span>© 2026 BidCa.ca · BC residents only</span>
        <span>Built by <a href="https://www.clsidea.com" className="text-ink-2 hover:text-red">CLS Idea</a></span>
      </div>
    </footer>
  );
}
