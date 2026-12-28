/**
 * LiveStrip - the latest real bid on each live lot, moving across a dark band under the first screen.
 * It holds while pointed at or focused, has its own pause button, and stands still (and can be scrolled) with reduced motion.
 * Data: GET /api/listings/recent-bids, again every 20 seconds. Renders nothing when there are no bids. Bidders are never named.
 */
import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { Pause, Play } from "lucide-react";
import { API } from "../../App";
import { formatPrice, formatRelative } from "../../lib/format";

const POLL_MS = 20000;

function Run({ bids, copy = false }) {
  return (
    <ul className="m-0 flex shrink-0 list-none items-center p-0" aria-hidden={copy || undefined}>
      {bids.map((b) => (
        <li key={b.id} className="shrink-0">
          <Link to={`/auctions/${b.listing_id}`} tabIndex={copy ? -1 : undefined} className="flex items-baseline gap-2 px-6 py-4 text-[16px] text-on-band underline-offset-4 hover:text-on-band hover:underline">
            <span className="text-[20px] font-extrabold tabular-nums">{formatPrice(b.amount)}</span>
            <span>{b.title}</span>
            <span className="opacity-75">{[b.city, formatRelative(b.created_at)].filter(Boolean).join(", ")}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export default function LiveStrip() {
  const [bids, setBids] = useState([]);
  const [on, setOn] = useState(true);
  useEffect(() => {
    let alive = true;
    const load = () => axios.get(`${API}/listings/recent-bids?limit=10`).then((r) => { if (alive) setBids(r.data?.bids || []); }).catch(() => {});
    load();
    const t = setInterval(load, POLL_MS);
    return () => { alive = false; clearInterval(t); };
  }, []);
  if (!bids.length) return null;
  const moves = bids.length > 3;
  const Icon = on ? Pause : Play;
  return (
    <section aria-label="Latest bids" className={`flex items-center bg-band text-on-band ${on ? "" : "strip-hold"}`} data-testid="live-strip">
      <div className="relative z-10 flex shrink-0 items-center gap-2 self-stretch bg-band pl-5 pr-3 text-[16px] font-bold sm:pl-8">
        <span className="live-badge h-2.5 w-2.5 rounded-full bg-red" aria-hidden="true" />Live bids
        {moves && <button type="button" onClick={() => setOn((v) => !v)} aria-label={on ? "Pause live bids" : "Play live bids"} data-testid="strip-pause" className="ml-1 hidden h-9 w-9 items-center justify-center rounded-full hover:bg-white/15 motion-safe:flex"><Icon size={15} aria-hidden="true" /></button>}
      </div>
      <div className="no-scrollbar min-w-0 flex-1 overflow-hidden motion-reduce:overflow-x-auto">
        <div className={`flex w-max ${moves ? "strip-run" : ""}`} style={{ "--run": `${bids.length * 7}s` }}>
          <Run bids={bids} />
          {moves && <div className="flex motion-reduce:hidden"><Run bids={bids} copy /></div>}
        </div>
      </div>
    </section>
  );
}
