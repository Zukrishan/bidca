/**
 * Formatting helpers shared across pages.
 * - timeLeft(endTime, now?) -> { ended, ms, urgent, text, short } ; text like "1d 06:42:10", "00:42:18", "Ended";
 *   short is easier to read at a glance: "2d 23h", "23h 55m", "54m 12s", "Ended"
 * - formatDate(iso, opts?) -> "Dec 14, 2026"; formatDate(iso, { time: true }) adds "6:11 PM"
 * - formatRelative(iso) -> "just now" | "5m ago" | "2h ago" | "3d ago" | "Dec 14"
 * - maskName("Olivia Johnson") -> "O***n"
 * - formatCAD(amount) re-exported from App.js
 */
export { formatCAD } from "../App";

const pad = (n) => String(n).padStart(2, "0");

export function timeLeft(endTime, now = Date.now()) {
  const end = endTime ? new Date(endTime).getTime() : NaN;
  if (Number.isNaN(end)) return { ended: false, ms: 0, urgent: false, text: "", short: "" };
  const ms = end - now;
  if (ms <= 0) return { ended: true, ms: 0, urgent: false, text: "Ended", short: "Ended" };
  const total = Math.floor(ms / 1000);
  const d = Math.floor(total / 86400);
  const h = Math.floor((total % 86400) / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const clock = `${pad(h)}:${pad(m)}:${pad(s)}`;
  const short = d > 0 ? `${d}d ${h}h` : h > 0 ? `${h}h ${pad(m)}m` : `${m}m ${pad(s)}s`;
  return { ended: false, ms, urgent: ms < 3600 * 1000, text: d > 0 ? `${d}d ${clock}` : clock, short };
}

export function formatDate(iso, { time = false } = {}) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const opts = { year: "numeric", month: "short", day: "numeric" };
  if (time) Object.assign(opts, { hour: "numeric", minute: "2-digit" });
  return new Intl.DateTimeFormat("en-CA", opts).format(d);
}

export function formatRelative(iso) {
  if (!iso) return "";
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return "";
  const diff = Math.floor((Date.now() - t) / 1000);
  if (diff < 45) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60) || 1}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  if (diff < 86400 * 7) return `${Math.floor(diff / 86400)}d ago`;
  return new Intl.DateTimeFormat("en-CA", { month: "short", day: "numeric" }).format(new Date(t));
}

export function maskName(name) {
  const n = (name || "").trim();
  if (!n) return "Bidder";
  if (n.length <= 2) return `${n[0]}***`;
  return `${n[0]}***${n[n.length - 1]}`;
}
