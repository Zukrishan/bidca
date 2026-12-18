import React, { useState } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import { toast } from "sonner";
import { useAuth, formatApiErrorDetail } from "../App";
import AuthLayout, { PRIMARY_BTN, ErrorBox } from "../components/bidca/AuthLayout";
import Field from "../components/bidca/Field";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from?.pathname || "/dashboard";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [locked, setLocked] = useState(false);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setLocked(false);
    setBusy(true);
    try {
      await login(email.trim(), password);
      toast.success("Welcome back");
      navigate(from, { replace: true });
    } catch (err) {
      if (err.response?.status === 429) {
        setLocked(true);
        setError(`${formatApiErrorDetail(err.response?.data?.detail)} You can also reset your password.`);
      } else {
        setError(formatApiErrorDetail(err.response?.data?.detail) || err.message);
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout title="Welcome back" subtitle="Sign in to bid and track your lots.">
      <ErrorBox testId="login-error">{!locked && error}</ErrorBox>
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate={false}>
        <Field
          label="Email" type="email" autoComplete="email" required inputClassName="h-12"
          value={email} onChange={(e) => setEmail(e.target.value)} data-testid="login-email"
        />
        <div>
          <div className="mb-1.5 flex justify-end">
            <Link to="/forgot-password" className="text-[13px] font-medium text-ink-2 underline hover:text-ink">Forgot password?</Link>
          </div>
          <Field
            label="Password" type="password" autoComplete="current-password" required inputClassName="h-12"
            value={password} onChange={(e) => setPassword(e.target.value)} data-testid="login-password"
          />
        </div>
        <button type="submit" disabled={busy} className={`${PRIMARY_BTN} mt-1`} data-testid="login-submit">
          {busy ? "Signing in..." : "Sign in"}
        </button>
      </form>
      <p className="mt-5 text-center text-sm text-ink-2">
        New to BidCa?{" "}
        <Link to="/register" className="font-semibold text-ink underline" data-testid="register-link">Create an account</Link>
      </p>
      {locked && (
        <div role="alert" data-testid="login-error" className="mt-5 rounded-xl bg-bad-bg px-3.5 py-3 text-[13px] leading-snug text-bad-fg">
          {error}
        </div>
      )}
    </AuthLayout>
  );
}
