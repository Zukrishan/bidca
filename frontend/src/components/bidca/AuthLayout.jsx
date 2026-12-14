/**
 * AuthLayout - shared layout for sign in / register / forgot / reset pages: Navbar, centred white card, Footer.
 * Props: title (string), subtitle (string/node), wide (bool, wider card for registration), children.
 */
import React from "react";
import Navbar from "../layout/Navbar";
import Footer from "../layout/Footer";

export default function AuthLayout({ title, subtitle, wide = false, children }) {
  return (
    <div className="flex min-h-screen flex-col bg-surface">
      <Navbar />
      <main className="flex flex-1 items-start justify-center px-5 py-10 sm:py-16">
        <section className={`w-full ${wide ? "max-w-[480px]" : "max-w-[440px]"} rounded-2xl border border-line bg-white p-6 sm:p-8`}>
          <h1 className="font-display text-[28px] font-extrabold tracking-[-0.03em]" data-testid="auth-title">{title}</h1>
          {subtitle && <p className="mb-6 mt-1.5 text-[15px] leading-relaxed text-ink-2">{subtitle}</p>}
          {children}
        </section>
      </main>
      <Footer />
    </div>
  );
}

export const PRIMARY_BTN =
  "inline-flex h-[50px] w-full items-center justify-center gap-2 rounded-full bg-ink text-base font-semibold text-white transition-colors hover:bg-ink-2 disabled:cursor-not-allowed disabled:opacity-50";

export function ErrorBox({ children, testId }) {
  if (!children) return null;
  return (
    <div role="alert" data-testid={testId} className="mb-4 rounded-xl bg-bad-bg px-3.5 py-3 text-[13px] leading-snug text-bad-fg">
      {children}
    </div>
  );
}
