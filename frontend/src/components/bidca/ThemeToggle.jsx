/** ThemeToggle - header button that switches between the night and light themes. */
import React from "react";
import { Moon, Sun } from "lucide-react";
import { useTheme } from "../../lib/theme";

export default function ThemeToggle({ className = "" }) {
  const { theme, toggle } = useTheme();
  const night = theme === "night";
  const label = night ? "Switch to light theme" : "Switch to night theme";
  const Icon = night ? Sun : Moon;
  return (
    <button type="button" onClick={toggle} aria-label={label} title={label} data-testid="theme-toggle"
      className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-md text-ink hover:bg-wash ${className}`}>
      <Icon size={21} strokeWidth={1.9} aria-hidden="true" />
    </button>
  );
}
