import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { useAuth, API, formatApiErrorDetail } from "../App";
import AppShell from "../components/layout/AppShell";
import Field from "../components/bidca/Field";

const POSTAL_RE = /^V\d[A-Z] ?\d[A-Z]\d$/;
const PREFS = [
  ["outbid", "I'm outbid"],
  ["won", "I win an auction or an offer is answered"],
  ["offers", "Someone bids on or makes an offer on my listing"],
  ["ending_soon", "A watched item is ending within the hour"],
  ["newsletter", "News and tips from BidCa"],
];
const DEFAULT_PREFS = { outbid: true, ending_soon: true, won: true, offers: true, newsletter: false };

const BTN = "inline-flex h-[46px] items-center justify-center rounded-full bg-ink px-6 text-[15px] font-semibold text-white hover:bg-ink-2 disabled:opacity-50";

function Row({ title, hint, danger, last, children }) {
  return (
    <section className={`grid gap-4 py-8 md:grid-cols-[220px_minmax(0,1fr)] md:gap-8 ${last ? "" : "border-b border-line"}`}>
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
  const [cities, setCities] = useState([]);
  const [profile, setProfile] = useState({ full_name: "", city: "", postal_code: "" });
  const [profileErr, setProfileErr] = useState({});
  const [savingProfile, setSavingProfile] = useState(false);
  const [pw, setPw] = useState({ current: "", next: "", confirm: "" });
  const [pwErr, setPwErr] = useState("");
  const [pwOk, setPwOk] = useState(false);
  const [savingPw, setSavingPw] = useState(false);
  const [prefs, setPrefs] = useState(DEFAULT_PREFS);
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [showDelete, setShowDelete] = useState(false);
  const [delPw, setDelPw] = useState("");
  const [delErr, setDelErr] = useState("");
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    axios.get(`${API}/cities`).then(({ data }) => setCities(data.cities || [])).catch(() => {});
  }, []);

  useEffect(() => {
    if (!user) return;
    setProfile({ full_name: user.full_name || "", city: user.city || "", postal_code: user.postal_code || "" });
    setPrefs({ ...DEFAULT_PREFS, ...(user.email_prefs || {}) });
  }, [user]);

  const saveProfile = async (e) => {
    e.preventDefault();
    const errs = {};
    if (!profile.full_name.trim()) errs.full_name = "Enter your full name.";
    if (!profile.city) errs.city = "Select your city.";
    if (!POSTAL_RE.test(profile.postal_code.toUpperCase().trim())) errs.postal_code = "Use a BC postal code like V6B 1A1.";
    setProfileErr(errs);
    if (Object.keys(errs).length) return;
    setSavingProfile(true);
    try {
      await axios.put(`${API}/users/me`, {
        full_name: profile.full_name.trim(), city: profile.city, postal_code: profile.postal_code.toUpperCase().trim(),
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

  const initials = (user?.full_name || "?").split(/\s+/).map((s) => s[0]).slice(0, 2).join("").toUpperCase();

  return (
    <AppShell title="Profile & settings">
      <div className="max-w-[900px]">
        <Row title="Public profile" hint="Shown on your listings.">
          <form onSubmit={saveProfile} className="flex flex-col gap-4" data-testid="profile-form">
            <div className="flex items-center gap-4">
              <span className="flex h-16 w-16 items-center justify-center rounded-full bg-ink text-[22px] font-bold text-white" aria-hidden="true">{initials}</span>
              <div className="min-w-0 text-sm text-ink-2">Signed in as <span className="break-all font-semibold text-ink">{user?.email}</span></div>
            </div>
            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              <Field label="Full name" inputClassName="h-12" value={profile.full_name} error={profileErr.full_name}
                onChange={(e) => setProfile({ ...profile, full_name: e.target.value })} />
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

        <Row title="Delete account" danger last>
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
