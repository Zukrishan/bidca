/**
 * Spinner - ink ring spinner.
 * Props: size (px, default 24), className, fullPage (bool; centres it in a min-h-screen white page).
 */
import React from "react";

export default function Spinner({ size = 24, className = "", fullPage = false }) {
  const ring = (
    <span
      role="status"
      aria-label="Loading"
      style={{ width: size, height: size }}
      className={`inline-block animate-spin rounded-full border-2 border-line-strong border-t-ink ${className}`}
    />
  );
  if (!fullPage) return ring;
  return <div className="flex min-h-screen items-center justify-center bg-white">{ring}</div>;
}
