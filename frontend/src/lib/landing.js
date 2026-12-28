/**
 * The landing page's first screen. An admin picks one for everybody (Admin > Landing page).
 * useLandingStyle() -> { style: "red" | "stage" | "coast" | null while unknown, previewing }.
 * The last known style is kept on the device, so returning visitors never see one first screen turn into another.
 * /?landing=stage shows a style without changing what visitors see.
 */
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import axios from "axios";
import { API } from "../App";

export const LANDING_STYLES = [
  { key: "red", name: "Big red", text: "Items cut out on BidCa red, with live price tags. A good everyday look." },
  { key: "stage", name: "On stage", text: "One item in the spotlight with its countdown and bids. Good for winter evenings and special sales." },
  { key: "coast", name: "Around BC", text: "The coast in a big photo, then photos of BC cities. Good for spring and summer." },
];
const KEY = "bidca:landing";
const known = (s) => (LANDING_STYLES.some((x) => x.key === s) ? s : null);

export function rememberLanding(style) {
  try { localStorage.setItem(KEY, style); } catch { /* private mode: asked again next time */ }
}

export function useLandingStyle() {
  const [params] = useSearchParams();
  const wanted = known(params.get("landing"));
  const [style, setStyle] = useState(() => { try { return known(localStorage.getItem(KEY)); } catch { return null; } });
  useEffect(() => {
    let alive = true;
    axios.get(`${API}/site/landing`, { timeout: 4000 })
      .then((r) => { const s = known(r.data?.style) || "red"; rememberLanding(s); if (alive) setStyle(s); })
      .catch(() => { if (alive) setStyle((s) => s || "red"); });
    return () => { alive = false; };
  }, []);
  return { style: wanted || style, previewing: Boolean(wanted) };
}
