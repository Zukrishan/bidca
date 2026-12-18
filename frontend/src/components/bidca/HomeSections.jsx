/**
 * HomeSections - richer pieces of the home page that still look complete when there are few or no listings.
 * HeroVisual (photo or BC illustration + proxy-bidding example), TrustStrip, Regions, LaunchPanel, Reveal.
 */
import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { MapPin, ShieldCheck, BadgeCheck, Gavel, ArrowUpRight } from "lucide-react";
import { HERO_PHOTO, REGIONS } from "../../lib/photos";

/** Fades and lifts its children into view once, when scrolled to. Static when reduced motion is preferred. */
export function Reveal({ as: Tag = "div", delay = 0, className = "", children, ...rest }) {
  const ref = useRef(null);
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") { setShown(true); return undefined; }
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) { setShown(true); io.disconnect(); }
      // The huge top margin counts everything above the viewport as seen, so a jump past a section never leaves it hidden.
    }, { rootMargin: "100000px 0px -8% 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return (
    <Tag ref={ref} className={`reveal ${shown ? "is-in" : ""} ${className}`} style={delay ? { transitionDelay: `${delay}ms` } : undefined} {...rest}>
      {children}
    </Tag>
  );
}

/** Layered BC mountains, a tree line, water and a red sun. Used where no photo is set. */
const MOODS = [
  { sky: ["#f6f5f2", "#e9e7e2"], far: "#c9c7c1", mid: "#8d8b86", sunX: 360 },
  { sky: ["#f5ece4", "#ead9cb"], far: "#cdbfb3", mid: "#8f8178", sunX: 118 },
  { sky: ["#eef1f1", "#dde3e4"], far: "#bfc7c9", mid: "#7f898b", sunX: 300 },
];
const TREES = Array.from({ length: 36 }, (_, i) => {
  const x = i * 14 - 4 + ((i * 7) % 5);
  const h = 22 + ((i * 37) % 19);
  const base = 404 - ((i * 13) % 9);
  return `M${x} ${base} L${x + 7} ${base - h} L${x + 14} ${base} Z`;
}).join(" ");

export function BCScenery({ className = "", variant = 0 }) {
  const m = MOODS[variant % MOODS.length];
  const gid = `bc-sky-${variant % MOODS.length}`;
  return (
    <svg viewBox="0 0 480 528" preserveAspectRatio="xMidYMid slice" className={className} aria-hidden="true">
      <defs>
        <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={m.sky[0]} />
          <stop offset="1" stopColor={m.sky[1]} />
        </linearGradient>
      </defs>
      <rect width="480" height="528" fill={`url(#${gid})`} />
      <circle cx={m.sunX} cy="150" r="44" fill="#E31B23" />
      <path d="M0 300 L70 226 L118 262 L190 166 L250 236 L300 196 L372 262 L430 214 L480 250 L480 528 L0 528 Z" fill={m.far} />
      <path d="M190 166 L214 198 L202 194 L192 204 L182 196 L170 200 Z" fill={m.sky[0]} />
      <path d="M300 196 L318 218 L308 215 L299 222 L290 216 L284 218 Z" fill={m.sky[0]} />
      <path d="M0 350 C60 318 110 300 170 318 C230 336 270 296 330 300 C390 304 430 330 480 322 L480 528 L0 528 Z" fill={m.mid} />
      <path d="M0 400 C80 386 160 378 240 386 C320 394 400 382 480 388 L480 528 L0 528 Z" fill="#232322" />
      <path d={TREES} fill="#232322" />
      <rect y="404" width="480" height="124" fill="#1a1a1a" />
      <g strokeLinecap="round">
        <line x1={m.sunX - 30} y1="424" x2={m.sunX + 30} y2="424" stroke="#E31B23" strokeWidth="3" opacity="0.75" />
        <line x1={m.sunX - 20} y1="436" x2={m.sunX + 20} y2="436" stroke="#E31B23" strokeWidth="3" opacity="0.5" />
        <line x1={m.sunX - 10} y1="448" x2={m.sunX + 10} y2="448" stroke="#E31B23" strokeWidth="3" opacity="0.3" />
        <g stroke="#333" strokeWidth="2">
          <line x1="30" y1="470" x2="110" y2="470" /><line x1="170" y1="488" x2="270" y2="488" /><line x1="330" y1="506" x2="430" y2="506" />
        </g>
      </g>
    </svg>
  );
}

const money = (n) => `$${n.toLocaleString("en-CA")}`;

/** Right side of the hero when there is no featured lot: scenery plus a worked proxy-bidding example. */
export function HeroVisual() {
  const rows = [
    ["Your maximum", "Only you can see it", 250, "text-ink"],
    ["Another bidder", "Bids against you", 120, "text-ink-2"],
    ["BidCa bids for you", "One step above them", 125, "text-red-text"],
  ];
  return (
    <div className="relative aspect-[4/4.4] overflow-hidden rounded-[20px] bg-wash" data-testid="hero-visual">
      {HERO_PHOTO.src
        ? <img src={HERO_PHOTO.src} alt={HERO_PHOTO.alt} className="h-full w-full object-cover" fetchpriority="high" />
        : <BCScenery className="h-full w-full" />}
      <div className="absolute left-4 top-4 flex items-center gap-2 rounded-full bg-white px-3 py-[7px] text-[13px] font-semibold text-ink">
        <MapPin size={14} className="text-red" aria-hidden="true" />Open to BC residents
      </div>
      <div className="absolute inset-x-4 bottom-4 rounded-[14px] bg-white/95 px-5 py-[18px] shadow-[0_8px_30px_rgba(0,0,0,0.08)] backdrop-blur-sm">
        <div className="flex items-center justify-between">
          <div className="text-[13px] font-semibold text-ink">How proxy bidding works</div>
          <div className="rounded-full bg-wash px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-3">Example</div>
        </div>
        <ul className="m-0 mt-3 list-none space-y-2.5 p-0">
          {rows.map(([label, sub, amount, tone], i) => (
            <li key={label} className="hero-row flex items-baseline justify-between gap-4" style={{ animationDelay: `${400 + i * 350}ms` }}>
              <div className="min-w-0">
                <div className="text-[15px] font-semibold text-ink">{label}</div>
                <div className="text-xs text-ink-3">{sub}</div>
              </div>
              <div className={`font-mono text-lg font-semibold tabular-nums ${tone}`}>{money(amount)}</div>
            </li>
          ))}
        </ul>
        <div className="mt-3 border-t border-line pt-3 text-[13px] text-ink-2">
          You're winning at <span className="font-mono font-semibold text-ink">{money(125)}</span>, not {money(250)}.
        </div>
      </div>
    </div>
  );
}

const TRUST = [
  [MapPin, "BC residents only", "Every buyer and seller is based in British Columbia."],
  [ShieldCheck, "Every listing reviewed", "An admin checks each listing before it goes live."],
  [BadgeCheck, "Verified sellers", "Sellers who confirm their ID carry the Verified badge."],
  [Gavel, "Proxy bidding", "Set your max once. BidCa bids the smallest step needed."],
];

export function TrustStrip() {
  return (
    <section aria-label="Why BidCa" className="mx-auto max-w-[1280px] px-5 sm:px-8">
      <div className="grid gap-px overflow-hidden rounded-2xl border border-line bg-line sm:grid-cols-2 lg:grid-cols-4">
        {TRUST.map(([Icon, title, text], i) => (
          <Reveal key={title} delay={i * 70} className="flex gap-3.5 bg-white p-5 sm:p-6">
            <span className="flex h-10 w-10 flex-none items-center justify-center rounded-full bg-wash text-ink">
              <Icon size={19} aria-hidden="true" />
            </span>
            <div>
              <div className="font-semibold text-ink">{title}</div>
              <p className="m-0 mt-1 text-[14px] leading-[1.5] text-ink-3">{text}</p>
            </div>
          </Reveal>
        ))}
      </div>
    </section>
  );
}

export function Regions() {
  return (
    <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-3">
      {REGIONS.map((r, i) => (
        <Reveal key={r.city} delay={(i % 3) * 70}>
          <Link to={`/auctions?city=${encodeURIComponent(r.city)}`}
            className="group relative block aspect-[16/10] overflow-hidden rounded-2xl bg-wash text-ink hover:text-ink">
            {r.src
              ? <img src={r.src} alt="" loading="lazy" className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.04]" />
              : <BCScenery variant={i} className="h-full w-full transition-transform duration-500 group-hover:scale-[1.04]" />}
            <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/10 to-transparent" />
            <div className="absolute inset-x-4 bottom-3.5 flex items-end justify-between gap-3 text-white sm:inset-x-5 sm:bottom-4">
              <div className="min-w-0">
                <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-white/75">{r.region}</div>
                <div className="truncate font-display text-lg font-bold tracking-[-0.01em] sm:text-2xl">{r.city}</div>
              </div>
              <span className="flex h-8 w-8 flex-none items-center justify-center rounded-full bg-white/15 backdrop-blur-sm transition-colors group-hover:bg-white group-hover:text-ink">
                <ArrowUpRight size={16} aria-hidden="true" />
              </span>
            </div>
          </Link>
        </Reveal>
      ))}
    </div>
  );
}

/** Shown in place of the two listing rows when nothing is live yet. */
export function LaunchPanel() {
  return (
    <Reveal className="grid items-center gap-8 overflow-hidden rounded-3xl border border-line bg-white p-7 sm:p-10 md:grid-cols-[minmax(0,1fr)_320px]" data-testid="launch-panel">
      <div>
        <p className="m-0 text-[13px] font-semibold uppercase tracking-[0.14em] text-red">Just opened</p>
        <h2 className="m-0 mt-3 font-display text-[28px] font-bold leading-[1.1] tracking-[-0.02em] sm:text-4xl">The first auctions are on their way.</h2>
        <p className="mt-4 max-w-[520px] text-[17px] leading-[1.55] text-ink-2">
          BidCa is new to British Columbia. List something now and it will be one of the first lots buyers see. An admin reviews every listing before it goes live.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link to="/create-listing" className="rounded-full bg-ink px-6 py-3.5 text-[15px] font-semibold text-white hover:bg-ink/85 hover:text-white">List an item</Link>
          <Link to="/register" className="rounded-full border border-line-strong px-6 py-3.5 text-[15px] font-semibold text-ink hover:bg-wash hover:text-ink">Create a free account</Link>
        </div>
      </div>
      <div className="relative hidden aspect-square overflow-hidden rounded-2xl md:block">
        <BCScenery variant={2} className="h-full w-full" />
      </div>
    </Reveal>
  );
}
