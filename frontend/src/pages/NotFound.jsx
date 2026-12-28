/** NotFound - 404 page (NotFound.dc.html). */
import React from "react";
import { Link } from "react-router-dom";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col bg-page font-sans text-ink">
      <Navbar />
      <main className="mx-auto w-full max-w-[1440px] flex-1 px-5 py-20 text-center sm:px-8 md:py-32" data-testid="not-found">
        <div className="font-mono text-[15px] text-red-text">Error 404</div>
        <h1 className="mt-4 type-page">This lot isn't on the block.</h1>
        <p className="mx-auto mt-5 max-w-[520px] text-lg leading-relaxed text-ink-2">
          The page may have moved, or the auction ended and was removed. Try a search, or see what's ending soon.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link to="/browse" className="rounded-md bg-ink px-7 py-[15px] font-semibold text-on-ink hover:bg-ink-2">Browse auctions</Link>
          <Link to="/" className="rounded-md border border-line-strong px-6 py-[15px] font-semibold hover:bg-wash">Go home</Link>
        </div>
      </main>
      <Footer />
    </div>
  );
}
