/** Contact - Contact.dc.html. POST /contact {name, email, topic, message}. */
import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import axios from "axios";
import { CheckCircle2 } from "lucide-react";
import { API, useAuth, formatApiErrorDetail } from "../App";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";
import Field from "../components/bidca/Field";

const TOPICS = [
  ["listing", "Report a listing or user"],
  ["account", "Account or sign-in"],
  ["bidding", "Bidding or offers"],
  ["safety", "Safety concern"],
  ["other", "Something else"],
];
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function Contact() {
  const { user } = useAuth();
  const [form, setForm] = useState({ name: "", email: "", topic: "listing", message: "" });
  const [touched, setTouched] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);
  const [serverError, setServerError] = useState("");

  useEffect(() => {
    if (user) setForm((f) => ({ ...f, name: f.name || user.full_name || "", email: f.email || user.email || "" }));
  }, [user]);

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const blur = (k) => () => setTouched((t) => ({ ...t, [k]: true }));

  const errors = {};
  if (!form.name.trim()) errors.name = "Enter your name.";
  if (!EMAIL_RE.test(form.email.trim())) errors.email = "Enter a valid email address.";
  if (form.message.trim().length < 10) errors.message = "Please write at least 10 characters.";
  else if (form.message.length > 5000) errors.message = "Keep your message under 5,000 characters.";
  const show = (k) => (touched[k] ? errors[k] : undefined);

  const submit = async (e) => {
    e.preventDefault();
    setTouched({ name: true, email: true, message: true });
    if (Object.keys(errors).length) return;
    setSubmitting(true);
    setServerError("");
    try {
      await axios.post(`${API}/contact`, { ...form, name: form.name.trim(), email: form.email.trim(), message: form.message.trim() });
      setSent(true);
    } catch (err) {
      setServerError(formatApiErrorDetail(err.response?.data?.detail) || "Could not send your message. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-white font-sans text-ink">
      <Navbar />
      <main className="flex-1" data-testid="contact-page">
        <section className="mx-auto grid max-w-[1280px] items-start gap-10 px-5 pb-[72px] pt-12 sm:px-8 md:pt-[72px] lg:grid-cols-[1fr_1.1fr] lg:gap-16">
          <div>
            <p className="mb-4 text-[13px] font-semibold uppercase tracking-[0.14em] text-red">Contact</p>
            <h1 className="m-0 font-display text-[40px] font-extrabold leading-[1.02] tracking-[-0.035em] md:text-[56px]">We're here to help.</h1>
            <p className="mt-5 text-lg leading-relaxed text-ink-2">Questions about a listing, an account, or a problem with a trade. We reply within one business day.</p>
            <dl className="mt-10 flex flex-col gap-6">
              <div>
                <dt className="text-xs uppercase tracking-[0.12em] text-ink-3">Email</dt>
                <dd className="m-0 mt-1.5 text-lg font-semibold"><a href="mailto:support@bidca.ca" className="hover:text-red">support@bidca.ca</a></dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-[0.12em] text-ink-3">Hours</dt>
                <dd className="m-0 mt-1.5 text-lg">Mon-Fri, 9 AM - 5 PM PT</dd>
              </div>
              <div>
                <dt className="text-xs uppercase tracking-[0.12em] text-ink-3">Before you write</dt>
                <dd className="m-0 mt-1.5">
                  <Link to="/how-it-works" className="underline">How it works</Link> · <Link to="/safety" className="underline">Safety tips</Link>
                </dd>
              </div>
            </dl>
          </div>

          {sent ? (
            <div className="rounded-3xl border border-line p-6 text-center sm:p-9" role="status" data-testid="contact-success">
              <CheckCircle2 size={40} strokeWidth={1.5} className="mx-auto text-ok-fg" aria-hidden="true" />
              <h2 className="mt-4 font-display text-2xl font-bold tracking-[-0.02em]">Message sent</h2>
              <p className="mx-auto mt-2 max-w-sm text-ink-2">Thanks, {form.name.split(" ")[0] || "friend"}. We will reply to {form.email} within one business day.</p>
              <button
                type="button"
                onClick={() => { setSent(false); setTouched({}); setForm((f) => ({ ...f, message: "" })); }}
                className="mt-6 rounded-full border border-line-strong px-6 py-2.5 text-sm font-semibold hover:bg-wash"
              >
                Send another message
              </button>
            </div>
          ) : (
            <form onSubmit={submit} noValidate className="flex flex-col gap-4 rounded-3xl border border-line p-6 sm:p-9" data-testid="contact-form">
              <div className="grid gap-3.5 sm:grid-cols-2">
                <Field label="Name" required value={form.name} onChange={set("name")} onBlur={blur("name")} error={show("name")} autoComplete="name" maxLength={100} />
                <Field label="Email" type="email" required value={form.email} onChange={set("email")} onBlur={blur("email")} error={show("email")} autoComplete="email" />
              </div>
              <Field label="Topic" as="select" value={form.topic} onChange={set("topic")}>
                {TOPICS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </Field>
              <Field
                label="Message"
                as="textarea"
                rows={5}
                required
                value={form.message}
                onChange={set("message")}
                onBlur={blur("message")}
                error={show("message")}
                hint="For a listing, include its link or title."
              />
              {serverError && <p role="alert" className="m-0 text-sm text-red-text">{serverError}</p>}
              <button
                type="submit"
                disabled={submitting}
                className="h-[52px] self-start rounded-full bg-ink px-7 text-base font-semibold text-white hover:bg-ink-2 disabled:opacity-60"
              >
                {submitting ? "Sending..." : "Send message"}
              </button>
            </form>
          )}
        </section>
      </main>
      <Footer />
    </div>
  );
}
