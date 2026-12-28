/**
 * Spinner - ink ring spinner, or the BidCa page loader.
 * Props: size (px, default 24), className,
 *        fullPage (bool; the BidCa loader: logo with a red bar sweeping under it, covering the page),
 *        inline (with fullPage: sits in the page flow under the navbar, bar only, no second logo).
 * The loader's styles live in public/index.html, where the same loader shows before the app starts.
 */
import React from "react";

export default function Spinner({ size = 24, className = "", fullPage = false, inline = false }) {
  if (fullPage) {
    return (
      <div className={`boot ${inline ? "boot--inline" : ""} ${className}`} role="status" aria-label="Loading">
        {!inline && <><img src="/logo_bidca.png" alt="BidCa.ca" className="logo-light" /><img src="/logo_bidca_night.png" alt="BidCa.ca" className="logo-night" /></>}
        <div className="boot-bar" />
      </div>
    );
  }
  return (
    <span
      role="status"
      aria-label="Loading"
      style={{ width: size, height: size }}
      className={`inline-block animate-spin rounded-full border-2 border-line-strong border-t-ink ${className}`}
    />
  );
}
