/** VerifyEmail - the page behind the link in the confirmation email: /verify-email?token=... */
import React, { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { CheckCircle2, AlertCircle } from "lucide-react";
import { useAuth, API, formatApiErrorDetail } from "../App";
import AuthLayout, { PRIMARY_BTN } from "../components/bidca/AuthLayout";
import Spinner from "../components/bidca/Spinner";

export default function VerifyEmail() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const { user, loading, refreshUser } = useAuth();
  const [state, setState] = useState(token ? "working" : "error"); // working | ok | error
  const [message, setMessage] = useState(token ? "" : "This link is missing its code. Open the link from your email again.");
  const [busy, setBusy] = useState(false);
  const started = useRef(false);

  useEffect(() => {
    if (!token || started.current) return;
    started.current = true; // the code works once, so never send it twice
    axios.post(`${API}/auth/verify-email`, { token })
      .then(() => { setState("ok"); return refreshUser(); })
      .catch((err) => {
        setState("error");
        setMessage(formatApiErrorDetail(err.response?.data?.detail) || "We could not confirm your email. Try again.");
      });
  }, [token, refreshUser]);

  const resend = async () => {
    setBusy(true);
    try {
      const { data } = await axios.post(`${API}/auth/resend-verification`);
      if (data.email_verified) { await refreshUser(); setState("ok"); }
      else toast.success("We sent a new confirmation email. Check your inbox.");
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not send the email. Try again.");
    } finally {
      setBusy(false);
    }
  };

  if (state === "working" || (loading && state === "error")) {
    return (
      <AuthLayout title="Confirming your email">
        <div className="flex items-center gap-3 py-4 text-ink-2" role="status"><Spinner /> One moment...</div>
      </AuthLayout>
    );
  }

  if (state === "ok") {
    return (
      <AuthLayout title="Email confirmed">
        <div data-testid="verify-email-success">
          <p className="flex items-start gap-2.5 text-[15px] leading-relaxed text-ok-fg">
            <CheckCircle2 size={20} className="mt-0.5 flex-none" aria-hidden="true" />
            Thanks. Your email address is confirmed and you can now bid and sell.
          </p>
          <Link to={user ? "/auctions" : "/login"} className={`${PRIMARY_BTN} mt-6`} data-testid="verify-email-continue">
            {user ? "Browse auctions" : "Sign in"}
          </Link>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="We couldn't confirm your email">
      <div data-testid="verify-email-error">
        <p role="alert" className="flex items-start gap-2.5 text-[15px] leading-relaxed text-bad-fg">
          <AlertCircle size={20} className="mt-0.5 flex-none" aria-hidden="true" />
          {message}
        </p>
        {user ? (
          user.email_verified ? (
            <Link to="/auctions" className={`${PRIMARY_BTN} mt-6`}>Your email is already confirmed. Browse auctions</Link>
          ) : (
            <button type="button" onClick={resend} disabled={busy} className={`${PRIMARY_BTN} mt-6`} data-testid="verify-email-resend-page">
              {busy ? "Sending..." : "Send me a new link"}
            </button>
          )
        ) : (
          <>
            <p className="mt-4 text-sm text-ink-2">Sign in, then use the banner at the top of the page to get a new link.</p>
            <Link to="/login" className={`${PRIMARY_BTN} mt-4`}>Sign in</Link>
          </>
        )}
      </div>
    </AuthLayout>
  );
}
