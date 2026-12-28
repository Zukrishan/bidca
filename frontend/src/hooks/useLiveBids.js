/**
 * useLiveBids(lots, onEnded) - returns the same lots with price and bid count kept live over the auction socket
 * ("bid_update", the event the lot page uses). A lot whose price changed since loading gets `justBid: true`.
 * onEnded runs when one of these auctions closes, so the page can reload its lots.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { io } from "socket.io-client";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || window.location.origin;
const idOf = (l) => l._id || l.id;

export default function useLiveBids(lots, onEnded) {
  const [live, setLive] = useState({});
  const ended = useRef(onEnded);
  ended.current = onEnded;
  const key = lots.filter((l) => l.listing_type !== "fixed_price").map(idOf).join(",");

  useEffect(() => {
    setLive({});
    if (!key) return undefined;
    const rooms = key.split(",");
    const socket = io(BACKEND_URL, { path: "/api/socket.io" });
    socket.on("connect", () => rooms.forEach((id) => socket.emit("join_auction", { auction_id: id })));
    socket.on("bid_update", (d) => {
      if (rooms.includes(d?.listing_id)) setLive((s) => ({ ...s, [d.listing_id]: { current_bid: d.current_bid, bid_count: d.bid_count, ...(d.bid_increment ? { bid_increment: d.bid_increment } : {}), justBid: true } }));
    });
    socket.on("auction_ended", () => ended.current?.());
    return () => socket.disconnect();
  }, [key]);

  return useMemo(() => lots.map((l) => (live[idOf(l)] ? { ...l, ...live[idOf(l)] } : l)), [lots, live]);
}
