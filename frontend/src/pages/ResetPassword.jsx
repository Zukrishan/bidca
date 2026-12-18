import React, { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import axios from "axios";
import { API, formatApiErrorDetail } from "../App";
import AuthLayout, { PRIMARY_BTN, ErrorBox } from "../components/bidca/AuthLayout";
import Field from "../components/bidca/Field";

export default function ResetPassword() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [invalid, setInvalid] = useState(!token);
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (password.length < 8) return setError("Password must be at least 8 characters.");
    if (password !== confirm) return setError("Passwords do not match.");
    setBusy(true);
    try {
      await axios.post(`${API}/auth/reset-password`, { token, new_password: password });
      setDone(true);
    } catch (err) {
      if (err.response?.status === 400) setInvalid(true);
      else setError(formatApiErrorDetail(err.response?.data?.detail) || "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <AuthLayout title="Set a new password">
        <div role="status" className="rounded-[14px] bg-ok-bg p-4 text-sm leading-relaxed text-ok-fg">
          <strong>Password has been reset.</strong> Sign in with your new password.
        </div>
        <Link to="/login" className={`${PRIMARY_BTN} mt-5`}>Sign in</Link>
      </AuthLayout>
    );
  }

  if (invalid) {
    return (
      <AuthLayout title="Set a new password">
        <div role="alert" className="rounded-xl bg-bad-bg px-3.5 py-3 text-[13px] text-bad-fg">
          Invalid or expired reset link.{" "}
          <Link to="/forgot-password" className="font-semibold underline">Send a new one</Link>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="Set a new password" subtitle="Choose a password of at least 8 characters.">
      <ErrorBox>{error}</ErrorBox>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <Field label="New password" type="password" autoComplete="new-password" required minLength={8} inputClassName="h-12"
          value={password} onChange={(e) => setPassword(e.target.value)} />
        <Field label="Confirm password" type="password" autoComplete="new-password" required inputClassName="h-12"
          value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        <button type="submit" disabled={busy} className={PRIMARY_BTN}>{busy ? "Resetting..." : "Reset password"}</button>
      </form>
    </AuthLayout>
  );
}
