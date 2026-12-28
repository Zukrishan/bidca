/**
 * Night and light themes. index.html sets the class on <html> before the first paint; this switches it and remembers
 * the choice on this device. useTheme() -> { theme: "night" | "light", toggle }.
 */
import { useSyncExternalStore } from "react";

const KEY = "bidca:theme";
const listeners = new Set();
const current = () => (document.documentElement.classList.contains("dark") ? "night" : "light");

export function setTheme(theme) {
  const night = theme === "night";
  document.documentElement.classList.toggle("dark", night);
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", night ? "#14070a" : "#fff6f2");
  try { localStorage.setItem(KEY, theme); } catch { /* private mode: the choice lasts for this visit */ }
  listeners.forEach((fn) => fn());
}

const subscribe = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };

export function useTheme() {
  const theme = useSyncExternalStore(subscribe, current);
  return { theme, toggle: () => setTheme(theme === "night" ? "light" : "night") };
}
