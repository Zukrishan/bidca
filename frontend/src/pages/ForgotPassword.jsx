import React, { useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { Mail } from "lucide-react";
import { API, formatApiErrorDetail } from "../App";
import AuthLayout, { PRIMARY_BTN, ErrorBox } from "../components/bidca/AuthLayout";
import Field from "../components/bidca/Field";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await axios.post(`${API}/auth/forgot-password`, { email: email.trim() });
      setSent(true);
    } catch (err) {
      if (err.response?.status === 429) setError("Too many requests. Please try again later.");
      else if (err.response && err.response.status < 500 && err.response.status !== 422) setSent(true);
      else setError(formatApiErrorDetail(err.response?.data?.detail) || "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout
      title="Forgot password"
      subtitle="Enter your email and we'll send a reset link. It works once, for one hour."
    >
      {!sent ? (
        <>
          <ErrorBox>{error}</ErrorBox>
          <form onSubmit={submit} className="flex flex-col gap-4">
            <Field
              label="Email" type="email" autoComplete="email" required inputClassName="h-12"
              value={email} onChange={(e) => setEmail(e.target.value)}
            />
            <button type="submit" disabled={busy} className={PRIMARY_BTN}>
              {busy ? "Sending..." : "Send reset link"}
            </button>
          </form>
        </>
      ) : (
        <div role="status" className="flex items-start gap-3 rounded-[14px] bg-wash p-4">
          <Mail className="mt-0.5 h-[22px] w-[22px] flex-none" strokeWidth={1.7} aria-hidden="true" />
          <div className="text-sm leading-relaxed">
            <strong>Check your inbox</strong>
            <div className="mt-0.5 text-ink-2">If that email is registered, a reset link is on its way.</div>
          </div>
        </div>
      )}
      <p className="mt-5 text-center text-sm">
        <Link to="/login" className="font-semibold text-ink underline">Back to sign in</Link>
      </p>
    </AuthLayout>
  );
}
