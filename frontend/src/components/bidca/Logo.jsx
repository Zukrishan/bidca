/**
 * Logo - BidCa logo (leaf + gavel + wordmark are all in the image), linked to "/". Each theme has its own file.
 * Props: height (px number, default 40; footer 34, sidebar 36, mobile 30), to ("/" by default; pass null for no link), className.
 */
import React from "react";
import { Link } from "react-router-dom";

export default function Logo({ height = 40, to = "/", className = "" }) {
  const style = { height, width: "auto" };
  const img = (
    <>
      <img src="/logo_bidca.png" alt="BidCa.ca" style={style} className="logo-light" />
      <img src="/logo_bidca_night.png" alt="BidCa.ca" style={style} className="logo-night" />
    </>
  );
  if (!to) return <span className={`flex ${className}`}>{img}</span>;
  return (
    <Link to={to} aria-label="BidCa home" className={`flex shrink-0 ${className}`} data-testid="logo-link">
      {img}
    </Link>
  );
}
