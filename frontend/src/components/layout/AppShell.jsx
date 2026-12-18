/**
 * AppShell - signed-in app layout: Navbar, 248px sidebar (Buying / Selling / Account groups, NavLink active
 * state), main column with PageHeader. Below lg the sidebar becomes a horizontally scrollable tab row.
 * Props: title (string), subtitle (string/node, small line above the title), actions (node, right of title),
 *        badges (optional object keyed by route path, e.g. { "/notifications": 3 } shown as mono counts),
 *        children (page content), hideFooter (bool, default false).
 */
import React from "react";
import { NavLink } from "react-router-dom";
import Navbar from "./Navbar";
import Footer from "./Footer";
import PageHeader from "../bidca/PageHeader";

const GROUPS = [
  ["Buying", [["/dashboard", "My bids"], ["/watchlist", "Watchlist"], ["/notifications", "Notifications"]]],
  ["Selling", [["/seller", "Seller dashboard"], ["/create-listing", "New listing"]]],
  ["Account", [["/settings", "Settings"], ["/verification", "Verification"]]],
];

export default function AppShell({ title, subtitle, actions, badges = {}, children, hideFooter = false }) {
  const side = ({ isActive }) =>
    `flex items-center justify-between rounded-[10px] px-3 py-2.5 text-[15px] text-ink hover:text-ink ${isActive ? "bg-wash font-semibold" : "font-normal hover:bg-surface"}`;
  const tab = ({ isActive }) =>
    `flex-none whitespace-nowrap rounded-full px-4 py-2 text-sm hover:text-ink ${isActive ? "bg-ink font-semibold text-white hover:text-white" : "bg-wash font-medium text-ink-2"}`;
  const badge = (to) =>
    badges[to] ? <span className="ml-2 font-mono text-xs text-red-text">{badges[to]}</span> : null;

  return (
    <div className="flex min-h-screen flex-col bg-white font-sans text-ink">
      <Navbar />

      <nav aria-label="Account sections" className="no-scrollbar flex gap-2 overflow-x-auto border-b border-line px-5 py-3 lg:hidden" data-testid="app-tabs">
        {GROUPS.flatMap(([, links]) => links).map(([to, label]) => (
          <NavLink key={to} to={to} className={tab}>{label}{badge(to)}</NavLink>
        ))}
      </nav>

      <div className="mx-auto flex w-full max-w-[1440px] flex-1">
        <aside className="hidden w-[248px] flex-none border-r border-line px-4 py-6 lg:block" data-testid="app-sidebar">
          <nav aria-label="Account sections" className="flex flex-col gap-1">
            {GROUPS.map(([group, links], i) => (
              <div key={group} className="flex flex-col gap-1">
                <div className={`px-3 pb-2 text-[11px] uppercase tracking-[0.14em] text-ink-3 ${i === 0 ? "pt-2" : "pt-5"}`}>{group}</div>
                {links.map(([to, label]) => (
                  <NavLink key={to} to={to} className={side}>
                    <span>{label}</span>{badge(to)}
                  </NavLink>
                ))}
              </div>
            ))}
          </nav>
        </aside>

        <main className="min-w-0 flex-1 px-5 pb-16 pt-8 sm:px-8 lg:px-12 lg:pt-10">
          {(title || actions) && <PageHeader title={title} subtitle={subtitle} actions={actions} className="mb-8" />}
          {children}
        </main>
      </div>
      {!hideFooter && <Footer />}
    </div>
  );
}
