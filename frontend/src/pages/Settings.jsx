import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { CheckCircle2, MailWarning } from "lucide-react";
import axios from "axios";
import { toast } from "sonner";
import { useAuth, API, formatApiErrorDetail } from "../App";
import AppShell from "../components/layout/AppShell";
import Field from "../components/bidca/Field";
import AvatarUploader from "../components/bidca/AvatarUploader";
import PreferredExchangePicker from "../components/bidca/PreferredExchangePicker";

const POSTAL_RE = /^V\d[A-Z] ?\d[A-Z]\d$/;
const DISPLAY_NAME_RE = /^[\p{L}\p{N}_ .-]+$/u;
const PREFS = [
  ["outbid", "I'm outbid"],
  ["won", "I win an auction or an offer is answered"],
  ["offers", "Someone bids on or makes an offer on my listing"],
  ["ending_soon", "A watched item is ending within the hour"],
  ["newsletter", "News and tips from BidCa"],
];
const DEFAULT_PREFS = { outbid: true, ending_soon: true, won: true, offers: true, newsletter: false };

const BTN = "inline-flex h-[46px] items-center justify-center rounded-full bg-ink px-6 text-[15px] font-semibold text-white hover:bg-ink-2 disabled:opacity-50";

function Row({ id, title, hint, danger, last, children }) {
  return (
    <section id={id} className={`grid gap-4 py-8 md:grid-cols-[220px_minmax(0,1fr)] md:gap-8 ${last ? "" : "border-b border-line"}`}>
      <div>
        <h2 className={`text-[17px] font-semibold ${danger ? "text-bad-fg" : ""}`}>{title}</h2>
        {hint && <p className="mt-1.5 text-sm leading-relaxed text-ink-3">{hint}</p>}
      </div>
      <div className="min-w-0">{children}</div>
    </section>
  );
}

export default function Settings() {
  const { user, refreshUser, logout } = useAuth();
  const navigate = useNavigate();
  const { hash } = useLocation();
  const [cities, setCities] = useState([]);
  const [profile, setProfile] = useState({ full_name: "", display_name: "", city: "", postal_code: "" });
  const [profileErr, setProfileErr] = useState({});
  const [savingProfile, setSavingProfile] = useState(false);
  const [pw, setPw] = useState({ current: "", next: "", confirm: "" });
  const [pwErr, setPwErr] = useState("");
  const [pwOk, setPwOk] = useState(false);
  const [savingPw, setSavingPw] = useState(false);
  const [prefs, setPrefs] = useState(DEFAULT_PREFS);
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [exchange, setExchange] = useState([]);
  const [savingExchange, setSavingExchange] = useState(false);
  const [resending, setResending] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [showDelete, setShowDelete] = useState(false);
  const [delPw, setDelPw] = useState("");
  const [delErr, setDelErr] = useState("");
  const [deleting, setDeleting] = useState(false);

  // Links such as /settings#your-data (from the Privacy Policy) jump to their section
  useEffect(() => {
    if (!hash) return;
    const el = document.getElementById(hash.slice(1));
    if (el) el.scrollIntoView({ block: "start" });
  }, [hash, user]);

  useEffect(() => {
    axios.get(`${API}/cities`).then(({ data }) => setCities(data.cities || [])).catch(() => {});
  }, []);

  useEffect(() => {
    if (!user) return;
    setProfile({
      full_name: user.full_name || "", display_name: user.display_name || "",
      city: user.city || "", postal_code: user.postal_code || "",
    });
    setExchange(user.preferred_exchange || []);
    setPrefs({ ...DEFAULT_PREFS, ...(user.email_prefs || {}) });
  }, [user]);

  const saveProfile = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!profile.full_name.trim()) errs.full_name = "Enter your full name.";
    if (!profile.city) errs.city = "Select your city.";
    const dn = profile.display_name.trim();
    if (dn && (dn.length < 2 || dn.length > 30)) errs.display_name = "Use 2 to 30 characters.";
    else if (dn && !DISPLAY_NAME_RE.test(dn)) errs.display_name = "Use only letters, numbers, spaces, dots, underscores and hyphens.";
    if (!POSTAL_RE.test(profile.postal_code.toUpperCase().trim())) errs.postal_code = "Use a BC postal code like V6B 1A1.";
    setProfileErr(errs);
    if (Object.keys(errs).length) return;
    setSavingProfile(true);
    try {
      await axios.put(`${API}/users/me`, {
        full_name: profile.full_name.trim(), display_name: dn, city: profile.city,
        postal_code: profile.postal_code.toUpperCase().trim(),
      });
      await refreshUser();
      toast.success("Profile saved");
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not save profile");
    } finally {
      setSavingProfile(false);
    }
  };

  const changePassword = async (e) => {
    e.preventDefault();
    setPwErr("");
    setPwOk(false);
    if (pw.next.length < 8) return setPwErr("New password must be at least 8 characters.");
    if (pw.next !== pw.confirm) return setPwErr("New passwords do not match.");
    setSavingPw(true);
    try {
      await axios.post(`${API}/auth/change-password`, { current_password: pw.current, new_password: pw.next });
      setPw({ current: "", next: "", confirm: "" });
      setPwOk(true);
    } catch (err) {
      setPwErr(formatApiErrorDetail(err.response?.data?.detail) || "Could not change password");
    } finally {
      setSavingPw(false);
    }
  };

  const savePrefs = async () => {
    setSavingPrefs(true);
    try {
      await axios.put(`${API}/users/me`, { email_prefs: prefs });
      await refreshUser();
      toast.success("Email preferences saved");
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not save preferences");
    } finally {
      setSavingPrefs(false);
    }
  };

  const saveExchange = async () => {
    setSavingExchange(true);
    try {
      await axios.put(`${API}/users/me`, { preferred_exchange: exchange });
      await refreshUser();
      toast.success("Exchange preferences saved");
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not save your preferences");
    } finally {
      setSavingExchange(false);
    }
  };

  const resendEmail = async () => {
    setResending(true);
    try {
      const { data } = await axios.post(`${API}/auth/resend-verification`);
      if (data.email_verified) await refreshUser();
      else toast.success("Confirmation email sent. Check your inbox.");
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not send the email. Try again.");
    } finally {
      setResending(false);
    }
  };

  const downloadData = async () => {
    setDownloading(true);
    try {
      const { data } = await axios.get(`${API}/account/export`, { responseType: "blob" });
      const url = URL.createObjectURL(data);
      const a = document.createElement("a");
      a.href = url;
      a.download = "bidca-my-data.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      toast.success("Your data was downloaded");
    } catch {
      toast.error("Could not download your data. Try again.");
    } finally {
      setDownloading(false);
    }
  };

  const deleteAccount = async (e) => {
    e.preventDefault();
    setDelErr("");
    setDeleting(true);
    try {
      await axios.delete(`${API}/users/me`, { data: { password: delPw } });
      try { await logout(); } catch { /* session already gone */ }
      toast.success("Your account has been deleted");
      navigate("/", { replace: true });
    } catch (err) {
      setDelErr(formatApiErrorDetail(err.response?.data?.detail) || "Could not delete account");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <AppShell title="Profile & settings">
      <div className="max-w-[900px]">
        <Row title="Profile picture" hint="Optional. Shown in the menu and on your public profile.">
          <AvatarUploader />
        </Row>

        <Row title="Public profile" hint="Shown on your listings.">
          <form onSubmit={saveProfile} className="flex flex-col gap-4" data-testid="profile-form">
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              <Field label="Full name" inputClassName="h-12" value={profile.full_name} error={profileErr.full_name}
                onChange={(e) => setProfile({ ...profile, full_name: e.target.value })} data-testid="settings-full-name" />
              <Field label="Display name (optional)" inputClassName="h-12" value={profile.display_name} error={profileErr.display_name}
                maxLength={30} autoComplete="nickname" data-testid="settings-display-name"
                hint="Other people see this instead of your full name. Leave it blank to use your full name."
                onChange={(e) => setProfile({ ...profile, display_name: e.target.value })} />
              <Field label="Email" inputClassName="h-12" value={user?.email || ""} readOnly disabled hint="Email can't be changed." />
              <Field as="select" label="City" inputClassName="h-12" value={profile.city} error={profileErr.city}
                onChange={(e) => setProfile({ ...profile, city: e.target.value })}>
                <option value="">Select city</option>
                {profile.city && !cities.includes(profile.city) && <option value={profile.city}>{profile.city}</option>}
                {cities.map((c) => <option key={c} value={c}>{c}</option>)}
              </Field>
              <Field label="Postal code" inputClassName="h-12 font-mono" value={profile.postal_code} error={profileErr.postal_code}
                placeholder="V6B 1A1"
                onChange={(e) => setProfile({ ...profile, postal_code: e.target.value.toUpperCase() })} />
            </div>
            <button type="submit" disabled={savingProfile} className={`${BTN} self-start`}>{savingProfile ? "Saving..." : "Save profile"}</button>
          </form>
        </Row>

        <Row title="How you like to exchange" hint="Shown to buyers and sellers. BidCa does not handle payment, so you agree the details with each other.">
          <div className="flex flex-col gap-4">
            <PreferredExchangePicker value={exchange} onChange={setExchange} />
            <button type="button" onClick={saveExchange} disabled={savingExchange} data-testid="save-exchange" className={`${BTN} self-start`}>
              {savingExchange ? "Saving..." : "Save preferences"}
            </button>
          </div>
        </Row>

        <Row title="Email address" hint="We email you a link to confirm it. You need a confirmed email to bid, sell and rate.">
          <div className="flex flex-col gap-3" data-testid="email-status">
            <div className="break-all text-[15px] font-semibold">{user?.email}</div>
            {user?.email_verified ? (
              <p className="m-0 flex items-center gap-2 text-sm font-semibold text-ok-fg" data-testid="email-confirmed">
                <CheckCircle2 size={18} aria-hidden="true" /> Confirmed
              </p>
            ) : (
              <>
                <p className="m-0 flex items-center gap-2 text-sm font-semibold text-warn-fg" data-testid="email-unconfirmed">
                  <MailWarning size={18} aria-hidden="true" /> Not confirmed yet
                </p>
                <button type="button" onClick={resendEmail} disabled={resending} data-testid="settings-resend" className={`${BTN} self-start`}>
                  {resending ? "Sending..." : "Resend confirmation email"}
                </button>
              </>
            )}
          </div>
        </Row>

        <Row title="Password" hint="At least 8 characters.">
          <form onSubmit={changePassword} className="flex max-w-[420px] flex-col gap-3.5">
            <Field label="Current password" type="password" autoComplete="current-password" required inputClassName="h-12"
              value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} />
            <Field label="New password" type="password" autoComplete="new-password" required inputClassName="h-12"
              value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} />
            <Field label="Confirm new password" type="password" autoComplete="new-password" required inputClassName="h-12"
              value={pw.confirm} onChange={(e) => setPw({ ...pw, confirm: e.target.value })} />
            {pwErr && <p role="alert" className="text-sm text-bad-fg">{pwErr}</p>}
            <div className="flex items-center gap-3.5">
              <button type="submit" disabled={savingPw} className={BTN}>{savingPw ? "Updating..." : "Change password"}</button>
              {pwOk && <span role="status" className="text-sm font-semibold text-ok-fg">Password updated</span>}
            </div>
          </form>
        </Row>

        <Row title="Email me when">
          <div className="flex flex-col gap-3.5 text-[15px]">
            {PREFS.map(([key, label]) => (
              <label key={key} className="flex items-center gap-3">
                <input type="checkbox" checked={!!prefs[key]} onChange={(e) => setPrefs({ ...prefs, [key]: e.target.checked })}
                  className="h-[18px] w-[18px] accent-ink" />
                {label}
              </label>
            ))}
            <button type="button" onClick={savePrefs} disabled={savingPrefs} className={`${BTN} mt-1 self-start`}>
              {savingPrefs ? "Saving..." : "Save preferences"}
            </button>
          </div>
        </Row>

        <Row id="your-data" title="Your data" hint="Your right to see what BidCa holds about you.">
          <p className="mb-3.5 max-w-[480px] text-sm leading-relaxed text-ink-2">
            Download a copy of your profile, listings, bids, offers, sales and purchases, ratings, watchlist, saved searches,
            notifications and the times you agreed to our terms. It does not include your password or your ID photos.
            See the <Link to="/privacy" className="underline">Privacy Policy</Link> for how we use it.
          </p>
          <button type="button" onClick={downloadData} disabled={downloading} data-testid="download-my-data" className={BTN}>
            {downloading ? "Preparing..." : "Download my data"}
          </button>
          <p className="mt-4 text-sm text-ink-3">
            New here? <Link to="/welcome" className="underline">Read the welcome guide again</Link>.
          </p>
        </Row>

        <Row id="delete-account" title="Delete account" danger last>
          <p className="mb-3.5 max-w-[480px] text-sm leading-relaxed text-ink-2">
            You can't delete your account while you have live listings or are the top bidder on an active auction. This can't be undone.
          </p>
          <button type="button" onClick={() => { setShowDelete(true); setDelErr(""); setDelPw(""); }}
            className="h-11 rounded-full border border-bad-fg/30 bg-white px-5 text-[15px] font-semibold text-bad-fg hover:bg-bad-bg">
            Delete my account
          </button>
        </Row>
      </div>

      {showDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={() => !deleting && setShowDelete(false)}>
          <form role="dialog" aria-modal="true" aria-labelledby="del-title" onSubmit={deleteAccount} onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => e.key === "Escape" && !deleting && setShowDelete(false)}
            className="w-full max-w-[420px] rounded-2xl bg-white p-6">
            <h2 id="del-title" className="font-display text-xl font-bold tracking-[-0.02em]">Delete your account?</h2>
            <p className="mb-4 mt-2 text-sm leading-relaxed text-ink-2">Enter your password to confirm. Your profile and account will be permanently removed.</p>
            <Field label="Password" type="password" autoComplete="current-password" required autoFocus inputClassName="h-12"
              value={delPw} onChange={(e) => setDelPw(e.target.value)} />
            {delErr && <p role="alert" className="mt-3 rounded-xl bg-bad-bg px-3.5 py-3 text-[13px] text-bad-fg">{delErr}</p>}
            <div className="mt-5 flex justify-end gap-3">
              <button type="button" onClick={() => setShowDelete(false)} disabled={deleting}
                className="h-11 rounded-full border border-line-strong px-5 text-[15px] font-semibold">Cancel</button>
              <button type="submit" disabled={deleting || !delPw}
                className="h-11 rounded-full bg-red px-5 text-[15px] font-semibold text-white hover:bg-red-text disabled:opacity-50">
                {deleting ? "Deleting..." : "Delete account"}
              </button>
            </div>
          </form>
        </div>
      )}
    </AppShell>
  );
}
