/**
 * VerifyEmailBanner - site-wide notice for signed-in users who have not confirmed their email yet.
 * Rendered once in App.js. Hidden for signed-out users, confirmed users and the /verify-email page itself.
 */
import React, { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { MailWarning } from "lucide-react";
import { useAuth, API, formatApiErrorDetail } from "../../App";

export default function VerifyEmailBanner() {
  const { user, refreshUser } = useAuth();
  const { pathname } = useLocation();
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const show = !!user && user.email_verified === false && pathname !== "/verify-email";

  // Picks up a confirmation done in another tab or on another device when the user comes back
  useEffect(() => {
    if (!show) return undefined;
    const onVisible = () => { if (document.visibilityState === "visible") refreshUser(); };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [show, refreshUser]);

  if (!show) return null;

  const resend = async () => {
    setBusy(true);
    try {
      const { data } = await axios.post(`${API}/auth/resend-verification`);
      if (data.email_verified) await refreshUser();
      else { setSent(true); toast.success("Confirmation email sent. Check your inbox."); }
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not send the email. Try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div role="region" aria-label="Email confirmation" data-testid="verify-email-banner"
      className="border-b border-warn-fg/20 bg-warn-bg text-warn-fg">
      <div className="mx-auto flex max-w-[1280px] flex-wrap items-center gap-x-4 gap-y-2 px-5 py-2.5 text-sm sm:px-8">
        <MailWarning size={18} strokeWidth={2} className="flex-none" aria-hidden="true" />
        <p className="m-0 min-w-0 flex-1 font-medium">
          Confirm your email to bid or sell.{" "}
          <span className="font-normal">{sent ? "We sent a new link to" : "We sent a link to"} {user.email}.</span>
        </p>
        <button type="button" onClick={resend} disabled={busy} data-testid="verify-email-resend"
          className="h-9 flex-none rounded-full border border-warn-fg/40 bg-white px-4 text-[13px] font-semibold text-ink hover:bg-surface disabled:opacity-50">
          {busy ? "Sending..." : "Resend email"}
        </button>
      </div>
    </div>
  );
}
