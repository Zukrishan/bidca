import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { useAuth, API, formatApiErrorDetail } from "../App";
import AuthLayout, { ErrorBox } from "../components/bidca/AuthLayout";
import Field from "../components/bidca/Field";

const POSTAL_RE = /^V\d[A-Z] ?\d[A-Z]\d$/;

function strength(pw) {
  let s = 0;
  if (pw.length >= 8) s++;
  if (pw.length >= 12) s++;
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) s++;
  if (/\d/.test(pw) && /[^A-Za-z0-9]/.test(pw)) s++;
  return Math.min(s, 4);
}
const LABELS = ["Too short", "Weak", "Okay", "Good", "Strong"];

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [f, setF] = useState({ full_name: "", email: "", password: "", city: "", postal_code: "" });
  const [cities, setCities] = useState([]);
  const [agree, setAgree] = useState(false);
  const [adult, setAdult] = useState(false);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    axios.get(`${API}/cities`).then(({ data }) => setCities(data.cities || [])).catch(() => {});
  }, []);

  const set = (k) => (e) => setF((p) => ({ ...p, [k]: e.target.value }));
  const score = useMemo(() => (f.password ? (f.password.length < 8 ? 0 : Math.max(1, strength(f.password))) : -1), [f.password]);
  const barColor = ["bg-bad-fg", "bg-warn-fg", "bg-warn-fg", "bg-ok-fg", "bg-ok-fg"][Math.max(score, 0)];

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    const errs = {};
    if (!f.full_name.trim()) errs.full_name = "Enter your full name.";
    if (f.password.length < 8) errs.password = "Use at least 8 characters.";
    if (!f.city) errs.city = "Select your city.";
    const postal = f.postal_code.toUpperCase().trim();
    if (!POSTAL_RE.test(postal)) errs.postal_code = "Use a BC postal code like V6B 1A1.";
    if (!adult) errs.adult = "You must be 19 or older to use BidCa.";
    if (!agree) errs.agree = "Please accept the Terms and Privacy Policy.";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await register({
        email: f.email.trim(), password: f.password, full_name: f.full_name.trim(),
        city: f.city, postal_code: postal, province: "British Columbia",
        age_confirmed: adult, terms_accepted: agree,
      });
      toast.success("Account created. Check your email to confirm your address.");
      navigate("/welcome", { replace: true });
    } catch (err) {
      setError(formatApiErrorDetail(err.response?.data?.detail) || err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout wide title="Create account" subtitle="For British Columbia residents.">
      <ErrorBox testId="register-error">{error}</ErrorBox>
      <form onSubmit={submit} className="flex flex-col gap-3.5" noValidate>
        <Field label="Full name" autoComplete="name" required inputClassName="h-[46px]" value={f.full_name}
          onChange={set("full_name")} error={errors.full_name} data-testid="register-name" />
        <Field label="Email" type="email" autoComplete="email" required inputClassName="h-[46px]" value={f.email}
          onChange={set("email")} data-testid="register-email" />
        <div>
          <Field label="Password" type="password" autoComplete="new-password" required inputClassName="h-[46px]"
            value={f.password} onChange={set("password")} error={errors.password} hint="At least 8 characters."
            data-testid="register-password" />
          {score >= 0 && (
            <div className="mt-2" aria-live="polite">
              <div className="flex gap-1" aria-hidden="true">
                {[1, 2, 3, 4].map((i) => (
                  <span key={i} className={`h-1 flex-1 rounded-sm ${score >= i ? barColor : "bg-line"}`} />
                ))}
              </div>
              <div className="mt-1 text-xs text-ink-2">{LABELS[score]}</div>
            </div>
          )}
        </div>
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-[1.3fr_1fr]">
          <Field as="select" label="City" required inputClassName="h-[46px]" value={f.city}
            onChange={set("city")} error={errors.city} data-testid="register-city">
            <option value="">Select city</option>
            {cities.map((c) => <option key={c} value={c}>{c}</option>)}
          </Field>
          <Field label="Postal code" required placeholder="V6B 1A1" autoComplete="postal-code"
            inputClassName="h-[46px] font-mono" value={f.postal_code}
            onChange={(e) => setF((p) => ({ ...p, postal_code: e.target.value.toUpperCase() }))}
            error={errors.postal_code} data-testid="register-postal" />
        </div>
        <div className="flex flex-col gap-3">
          <div>
            <label className="flex items-start gap-2.5 text-[13px] leading-snug text-ink-2">
              <input type="checkbox" checked={adult} onChange={(e) => setAdult(e.target.checked)}
                aria-invalid={errors.adult ? true : undefined} data-testid="register-age"
                className="mt-0.5 h-[18px] w-[18px] flex-none accent-ink" />
              <span>I'm 19 or older <span aria-hidden="true" className="text-red-text">*</span></span>
            </label>
            {errors.adult && <p role="alert" className="mt-1 text-xs font-medium text-red-text">{errors.adult}</p>}
          </div>
          <div>
            <label className="flex items-start gap-2.5 text-[13px] leading-snug text-ink-2">
              <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)}
                aria-invalid={errors.agree ? true : undefined} data-testid="register-terms"
                className="mt-0.5 h-[18px] w-[18px] flex-none accent-ink" />
              <span>I agree to the <Link to="/terms" className="underline">Terms of Service</Link> and <Link to="/privacy" className="underline">Privacy Policy</Link> <span aria-hidden="true" className="text-red-text">*</span></span>
            </label>
            {errors.agree && <p role="alert" className="mt-1 text-xs font-medium text-red-text">{errors.agree}</p>}
          </div>
        </div>
        <button type="submit" disabled={busy} data-testid="register-submit"
          className="inline-flex h-[50px] w-full items-center justify-center rounded-full bg-red text-base font-semibold text-white transition-colors hover:bg-red-text disabled:opacity-50">
          {busy ? "Creating account..." : "Create account"}
        </button>
      </form>
      <p className="mt-5 text-center text-sm text-ink-2">
        Already have an account? <Link to="/login" className="font-semibold text-ink underline">Sign in</Link>
      </p>
    </AuthLayout>
  );
}
