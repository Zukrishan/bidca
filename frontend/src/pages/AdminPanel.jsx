/** AdminPanel - Admin.dc.html, rendered inside AdminShell. Section synced to ?section=. */
import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { ImageOff, IdCard, UserRound, Search, RefreshCw, CopyCheck } from "lucide-react";
import { API, formatApiErrorDetail, formatCAD } from "../App";
import AdminShell, { ADMIN_SECTIONS } from "../components/layout/AdminShell";
import EmptyState from "../components/bidca/EmptyState";
import Spinner from "../components/bidca/Spinner";
import StatusPill from "../components/bidca/StatusPill";
import { VerifiedBadge, IdCheckedBadge, TierBadge } from "../components/bidca/Reputation";
import { formatRelative, formatDate } from "../lib/format";
import { LANDING_STYLES, rememberLanding } from "../lib/landing";

const origin = () => API.replace(/\/api$/, "");
const errMsg = (e) => formatApiErrorDetail(e.response?.data?.detail) || "Something went wrong";
const card = "rounded-lg border border-line bg-card p-5 sm:px-6 sm:py-[22px]";
const btnOutline = "h-[38px] rounded-lg border border-line-strong bg-card px-3.5 text-sm font-semibold hover:bg-wash disabled:opacity-50";
const btnDark = "h-[38px] rounded-lg bg-ink px-3.5 text-sm font-semibold text-on-ink hover:bg-ink-2 disabled:opacity-50";

function ConfirmDialog({ confirm, onCancel }) {
  const ref = useRef(null);
  useEffect(() => {
    if (!confirm) return undefined;
    ref.current?.focus();
    const onKey = (e) => e.key === "Escape" && onCancel();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [confirm, onCancel]);
  if (!confirm) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" onClick={onCancel}>
      <div role="alertdialog" aria-modal="true" aria-labelledby="confirm-title" className="w-full max-w-sm rounded-2xl bg-card p-6" onClick={(e) => e.stopPropagation()}>
        <h2 id="confirm-title" className="m-0 type-block">{confirm.title}</h2>
        <p className="mt-2 text-[15px] text-ink-2">{confirm.body}</p>
        <div className="mt-5 flex justify-end gap-2">
          <button type="button" ref={ref} onClick={onCancel} className={btnOutline}>Cancel</button>
          <button type="button" onClick={() => { const fn = confirm.onConfirm; onCancel(); fn(); }} className={`h-[38px] rounded-lg px-3.5 text-sm font-semibold ${confirm.danger ? "bg-red-deep text-white hover:bg-red" : "bg-ink text-on-ink hover:bg-ink-2"}`} data-testid="confirm-ok">
            {confirm.label || "Confirm"}
          </button>
        </div>
      </div>
    </div>
  );
}

function useLoad(fn, deps) {
  const [state, setState] = useState({ data: null, loading: true, error: "" });
  const run = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: "" }));
    try {
      setState({ data: await fn(), loading: false, error: "" });
    } catch (e) {
      setState({ data: null, loading: false, error: errMsg(e) });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => { run(); }, [run]);
  return [state, run];
}

function Async({ state, retry, empty, children }) {
  if (state.loading && !state.data) return <div className="flex justify-center py-14"><Spinner /></div>;
  if (state.error) {
    return (
      <div role="alert" className="flex flex-wrap items-center gap-3 rounded-xl bg-bad-bg px-4 py-3 text-sm text-bad-fg">
        {state.error}
        <button type="button" onClick={retry} className="inline-flex items-center gap-1.5 font-semibold underline"><RefreshCw size={14} />Retry</button>
      </div>
    );
  }
  if (empty) return empty;
  return children;
}

function Thumb({ src, className = "h-14 w-14" }) {
  return (
    <div className={`flex-none overflow-hidden rounded-lg bg-wash ${className}`}>
      {src ? <img src={src} alt="" className="h-full w-full object-cover" /> : <div className="flex h-full w-full items-center justify-center text-ink-3"><ImageOff size={20} /></div>}
    </div>
  );
}

function PrivateImage({ url, alt, icon: Icon }) {
  const [src, setSrc] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let objUrl; let dead = false;
    const full = /^https?:/.test(url) ? url : `${origin()}${url}`;
    // Only our own private uploads need the auth cookie; other hosts load as a plain <img>.
    if (!full.startsWith(origin())) { setSrc(full); return undefined; }
    axios.get(full, { responseType: "blob" })
      .then((r) => { if (!dead) { objUrl = URL.createObjectURL(r.data); setSrc(objUrl); } })
      .catch(() => !dead && setFailed(true));
    return () => { dead = true; if (objUrl) URL.revokeObjectURL(objUrl); };
  }, [url]);
  return (
    <a href={src || undefined} target="_blank" rel="noreferrer" aria-label={`${alt} (open full size)`} className="flex aspect-[1.58] flex-1 items-center justify-center overflow-hidden rounded-lg bg-wash text-ink-3">
      {src ? <img src={src} alt={alt} className="h-full w-full object-cover" /> : failed ? <span className="px-2 text-center text-xs">Could not load image</span> : <Icon size={32} strokeWidth={1.3} aria-hidden="true" />}
    </a>
  );
}

function SectionCard({ title, aside, children, className = "" }) {
  return (
    <section className={`${card} ${className}`}>
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="m-0 type-block">{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

/* ---------- listings ---------- */
function ListingRow({ l, busy, onApprove, onReject, onDelete }) {
  const pending = l.status === "pending";
  return (
    <div className="grid grid-cols-[56px_minmax(0,1fr)] items-center gap-x-4 gap-y-3 border-t border-line pt-3.5 sm:grid-cols-[56px_minmax(0,1fr)_90px_auto]" data-testid={`admin-listing-${l._id}`}>
      <Thumb src={l.images?.[0]} />
      <div className="min-w-0">
        <div className="truncate text-[15px] font-semibold">{l.title}</div>
        <div className="mt-0.5 text-[13px] text-ink-3">{[l.seller_name, l.category, l.created_at && formatRelative(l.created_at)].filter(Boolean).join(" · ")}</div>
        {l.duplicate_of && (
          <Link to={`/auctions/${l.duplicate_of}`} target="_blank" rel="noreferrer" data-testid="duplicate-flag"
            className="mt-1.5 inline-flex items-center gap-1.5 rounded-md bg-warn-bg px-2.5 py-1 text-xs font-semibold text-warn-fg hover:text-warn-fg">
            <CopyCheck size={13} aria-hidden="true" />Possible duplicate, view the original
          </Link>
        )}
      </div>
      <div className="col-start-2 flex items-center gap-3 font-mono font-semibold sm:col-start-auto sm:justify-end">
        {formatCAD(l.current_bid ?? l.starting_bid)}
        {!pending && <StatusPill status={l.status} />}
      </div>
      <div className="col-span-2 flex flex-wrap justify-end gap-2 sm:col-span-1">
        {pending && <button type="button" disabled={busy} onClick={() => onReject(l)} className={btnOutline}>Reject</button>}
        {pending && <button type="button" disabled={busy} onClick={() => onApprove(l)} className={btnDark}>Approve</button>}
        <button type="button" disabled={busy} onClick={() => onDelete(l)} className={`${btnOutline} text-bad-fg`}>Delete</button>
      </div>
    </div>
  );
}

function useListingActions(reload, ask) {
  const [busy, setBusy] = useState(false);
  const act = async (fn, ok) => {
    setBusy(true);
    try { await fn(); toast.success(ok); await reload(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return {
    busy,
    approve: (l) => act(() => axios.put(`${API}/admin/listings/${l._id}`, { status: "active" }), "Listing approved"),
    reject: (l) => ask({ title: "Reject this listing?", body: `"${l.title}" will be rejected and the seller notified.`, label: "Reject", danger: true, onConfirm: () => act(() => axios.put(`${API}/admin/listings/${l._id}`, { status: "rejected" }), "Listing rejected") }),
    remove: (l) => ask({ title: "Delete this listing?", body: `"${l.title}" and its bids will be permanently deleted. This cannot be undone.`, label: "Delete", danger: true, onConfirm: () => act(() => axios.delete(`${API}/admin/listings/${l._id}`), "Listing deleted") }),
  };
}

function ListingsPanel({ ask, onChanged }) {
  const [status, setStatus] = useState("pending");
  const [state, reload] = useLoad(async () => (await axios.get(`${API}/admin/listings`, { params: { status, limit: 50 } })).data, [status]);
  const a = useListingActions(async () => { await reload(); onChanged(); }, ask);
  const list = state.data?.listings || [];
  return (
    <SectionCard
      title="Listings"
      aside={
        <label className="flex items-center gap-2 text-sm text-ink-2">Status
          <select value={status} onChange={(e) => setStatus(e.target.value)} className="h-9 rounded-lg border border-line-strong bg-card px-2.5 text-sm text-ink">
            {["pending", "active", "rejected", "sold", "unsold", "ended"].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
      }
    >
      <div className="mt-3">
        <Async state={state} retry={reload} empty={!state.loading && !list.length ? <EmptyState title={`No ${status} listings`} description="Nothing to review here." /> : null}>
          {list.map((l) => <ListingRow key={l._id} l={l} busy={a.busy} onApprove={a.approve} onReject={a.reject} onDelete={a.remove} />)}
          {state.data?.total > list.length && <p className="mt-4 text-sm text-ink-3">Showing {list.length} of {state.data.total}.</p>}
        </Async>
      </div>
    </SectionCard>
  );
}

/* ---------- verifications ---------- */
function VerificationCard({ v, busy, onReview }) {
  return (
    <div className={card} data-testid={`admin-verification-${v._id}`}>
      <div className="flex gap-3">
        <PrivateImage url={v.government_id_url} alt={`Government ID of ${v.user_name}`} icon={IdCard} />
        <PrivateImage url={v.selfie_url} alt={`Selfie of ${v.user_name}`} icon={UserRound} />
      </div>
      <div className="mt-3.5 font-semibold">{v.user_name || "Unknown user"}</div>
      <div className="mt-0.5 text-[13px] text-ink-3">{v.user_email} · submitted {formatRelative(v.created_at)}</div>
      <div className="mt-3 flex gap-2">
        <button type="button" disabled={busy} onClick={() => onReview(v, "rejected")} className="h-[42px] flex-1 rounded-lg border border-line-strong bg-card font-semibold hover:bg-wash disabled:opacity-50">Reject</button>
        <button type="button" disabled={busy} onClick={() => onReview(v, "approved")} className="h-[42px] flex-1 rounded-lg bg-[#1f6b3a] font-semibold text-white hover:opacity-90 disabled:opacity-50">Approve</button>
      </div>
    </div>
  );
}

function VerificationsPanel({ ask, onChanged }) {
  const [state, reload] = useLoad(async () => (await axios.get(`${API}/admin/verifications`, { params: { status: "pending", limit: 50 } })).data, []);
  const [busy, setBusy] = useState(false);
  const review = (v, status) => {
    const go = async () => {
      setBusy(true);
      try { await axios.put(`${API}/admin/verifications/${v._id}`, null, { params: { status } }); toast.success(`Verification ${status}`); await reload(); onChanged(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
    };
    if (status === "rejected") ask({ title: "Reject verification?", body: `${v.user_name || "This user"} will be told their verification was rejected.`, label: "Reject", danger: true, onConfirm: go });
    else go();
  };
  const list = state.data?.verifications || [];
  return (
    <Async state={state} retry={reload} empty={!state.loading && !list.length ? <EmptyState title="No pending verifications" description="New ID checks will show up here." /> : null}>
      <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
        {list.map((v) => <VerificationCard key={v._id} v={v} busy={busy} onReview={review} />)}
      </div>
    </Async>
  );
}

/* ---------- reports ---------- */
const RESOLUTION_TEXT = {
  dismissed: "Dismissed",
  resolved: "Marked as resolved",
  listing_removed: "Listing removed",
  seller_suspended: "Seller suspended",
};

function ReportItem({ r, actions }) {
  const [note, setNote] = useState("");
  const open = r.status === "pending";
  const noteId = `report-note-${r._id}`;
  return (
    <div className="border-t border-line pt-3 text-sm" data-testid={`admin-report-${r._id}`}>
      <div className="flex justify-between gap-2"><strong>{r.reason}</strong><span className="text-[13px] text-ink-3">{formatRelative(r.created_at)}</span></div>
      <div className="mt-0.5 text-ink-2">
        {r.listing_id ? (
          <Link to={`/auctions/${r.listing_id}`} target="_blank" rel="noreferrer" className="font-medium underline">{r.listing_title || "View listing"}</Link>
        ) : (r.listing_title || "Listing removed")}
        {r.listing_status && r.listing_status !== "active" && <span className="ml-2 text-[13px] text-ink-3">({r.listing_status})</span>}
      </div>
      {r.description && <p className="mb-0 mt-1 text-ink-2">{r.description}</p>}
      <div className="mt-1 text-[13px] text-ink-3">
        {r.reporter_email ? `Reported by ${r.reporter_email}` : "Reporter account removed"} on {formatDate(r.created_at)}
        {r.seller_name ? ` · Seller: ${r.seller_name}` : ""}
      </div>
      {!open && (
        <div className="mt-2 rounded-xl bg-wash px-3.5 py-2.5 text-[13px] text-ink-2" data-testid="report-outcome">
          <strong className="text-ink">{RESOLUTION_TEXT[r.resolution] || "Handled"}</strong>
          {r.resolved_by_name ? ` by ${r.resolved_by_name}` : ""}{r.resolved_at ? `, ${formatRelative(r.resolved_at)}` : ""}
          {r.admin_note && <p className="mb-0 mt-1">Note: {r.admin_note}</p>}
        </div>
      )}
      {open && actions && (
        <div className="mt-3">
          <label htmlFor={noteId} className="text-[13px] text-ink-3">Note for the record (optional)</label>
          <input id={noteId} value={note} maxLength={1000} onChange={(e) => setNote(e.target.value)}
            className="mt-1 h-10 w-full rounded-lg border border-line-strong px-3 text-sm outline-none focus:border-ink" />
          <div className="mt-2.5 flex flex-wrap gap-2">
            <button type="button" disabled={actions.busy} onClick={() => actions.dismiss(r, note)} className={btnOutline} data-testid="report-dismiss">Dismiss</button>
            <button type="button" disabled={actions.busy} onClick={() => actions.resolve(r, note)} className={btnDark} data-testid="report-resolve">Mark resolved</button>
            <button type="button" disabled={actions.busy || !r.listing_id || r.listing_status === "rejected"} onClick={() => actions.removeListing(r, note)} className={`${btnOutline} text-bad-fg`} data-testid="report-remove-listing">Remove listing</button>
            <button type="button" disabled={actions.busy || !r.seller_id} onClick={() => actions.suspendSeller(r, note)} className={`${btnOutline} text-bad-fg`} data-testid="report-suspend-seller">Suspend seller</button>
          </div>
        </div>
      )}
    </div>
  );
}

function useReportActions(reload, ask) {
  const [busy, setBusy] = useState(false);
  const run = async (r, action, note, ok) => {
    setBusy(true);
    try {
      await axios.put(`${API}/admin/reports/${r._id}`, { action, admin_note: note.trim() || null });
      toast.success(ok);
      await reload();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return {
    busy,
    dismiss: (r, n) => run(r, "dismiss", n, "Report dismissed"),
    resolve: (r, n) => run(r, "resolve", n, "Report marked as resolved"),
    removeListing: (r, n) => ask({ title: "Remove this listing?", body: `"${r.listing_title}" will be rejected and the seller told. The report is closed.`, label: "Remove listing", danger: true, onConfirm: () => run(r, "remove_listing", n, "Listing removed") }),
    suspendSeller: (r, n) => ask({ title: "Suspend this seller?", body: `${r.seller_name || "The seller"} will not be able to bid or list until you unsuspend them in Users. The report is closed.`, label: "Suspend seller", danger: true, onConfirm: () => run(r, "suspend_seller", n, "Seller suspended") }),
  };
}

function ReportsPanel({ ask, onChanged }) {
  const [filter, setFilter] = useState("open");
  const [state, reload] = useLoad(async () => (await axios.get(`${API}/admin/reports`, { params: { status: filter, limit: 50 } })).data, [filter]);
  const actions = useReportActions(async () => { await reload(); onChanged(); }, ask);
  const list = state.data?.reports || [];
  const tab = (key, label) => (
    <button key={key} type="button" aria-pressed={filter === key} onClick={() => setFilter(key)} data-testid={`reports-filter-${key}`}
      className={`h-9 rounded-md border px-4 text-sm font-semibold ${filter === key ? "border-ink bg-ink text-on-ink" : "border-line-strong bg-card hover:bg-wash"}`}>{label}</button>
  );
  return (
    <SectionCard title="Reported listings" aside={<span className="font-mono text-[13px] text-ink-3">{state.data?.total ?? 0} {filter}</span>}>
      <div className="mt-3 flex gap-2" role="group" aria-label="Filter reports">{tab("open", "Open")}{tab("handled", "Handled")}</div>
      <div className="mt-4 flex flex-col gap-3">
        <Async state={state} retry={reload} empty={!state.loading && !list.length ? <EmptyState title={filter === "open" ? "No open reports" : "No handled reports yet"} description={filter === "open" ? "Nothing needs a decision right now." : "Reports you act on will show up here."} /> : null}>
          {list.map((r) => <ReportItem key={r._id} r={r} actions={actions} />)}
        </Async>
      </div>
    </SectionCard>
  );
}

/* ---------- users ---------- */
function UsersPanel({ ask, me }) {
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  useEffect(() => { const t = setTimeout(() => setSearch(q.trim()), 300); return () => clearTimeout(t); }, [q]);
  const [state, reload] = useLoad(async () => (await axios.get(`${API}/admin/users`, { params: { search: search || undefined, limit: 50 } })).data, [search]);
  const [busy, setBusy] = useState(false);
  const update = async (u, body, ok) => {
    setBusy(true);
    try { await axios.put(`${API}/admin/users/${u._id}`, body); toast.success(ok); await reload(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const status = (u) => (u.is_banned ? "Banned" : u.is_suspended ? "Suspended" : "Active");
  const actions = (u) => {
    if (u.role === "admin") return null;
    const link = "text-[13px] font-semibold underline disabled:opacity-50";
    return (
      <div className="flex justify-end gap-3">
        {u.is_banned ? (
          <button type="button" disabled={busy} className={link} onClick={() => update(u, { is_banned: false }, "User unbanned")}>Unban</button>
        ) : (
          <>
            {u.is_suspended ? (
              <button type="button" disabled={busy} className={link} onClick={() => update(u, { is_suspended: false }, "User unsuspended")}>Unsuspend</button>
            ) : (
              <button type="button" disabled={busy} className={link} onClick={() => ask({ title: "Suspend this user?", body: `${u.full_name} will not be able to bid or list until unsuspended.`, label: "Suspend", danger: true, onConfirm: () => update(u, { is_suspended: true }, "User suspended") })}>Suspend</button>
            )}
            <button type="button" disabled={busy} className={`${link} text-bad-fg`} onClick={() => ask({ title: "Ban this user?", body: `${u.full_name} will be banned from BidCa.`, label: "Ban", danger: true, onConfirm: () => update(u, { is_banned: true }, "User banned") })}>Ban</button>
          </>
        )}
      </div>
    );
  };
  const list = state.data?.users || [];
  return (
    <SectionCard
      title="Users"
      aside={
        <label className="flex h-10 w-full max-w-[280px] items-center gap-2 rounded-md border border-line-strong px-3.5 sm:w-[280px]">
          <Search size={16} className="text-ink-3" aria-hidden="true" />
          <input type="search" aria-label="Search users" placeholder="Name or email" value={q} onChange={(e) => setQ(e.target.value)} className="min-w-0 flex-1 border-0 bg-transparent text-sm outline-none" />
        </label>
      }
    >
      <div className="mt-3">
        <Async state={state} retry={reload} empty={!state.loading && !list.length ? <EmptyState title="No users found" description="Try a different name or email." /> : null}>
          <div className="relative overflow-x-auto">
            <table className="w-full min-w-[760px] border-collapse text-sm">
              <thead>
                <tr className="text-left text-[13px] text-ink-3">
                  <th scope="col" className="py-2.5 font-medium">Name</th><th scope="col" className="py-2.5 font-medium">City</th>
                  <th scope="col" className="py-2.5 font-medium">Role</th><th scope="col" className="py-2.5 font-medium">Status</th><th scope="col" className="py-2.5 font-medium">Badges</th>
                  <th scope="col" className="py-2.5 text-right font-medium">Joined</th><th scope="col" className="py-2.5 pl-4"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {list.map((u) => (
                  <tr key={u._id} className="border-t border-line" data-testid={`admin-user-${u._id}`}>
                    <td className="py-3"><div className="font-semibold">{u.full_name}{me?.id === u._id || me?._id === u._id ? " (you)" : ""}</div><div className="text-[13px] text-ink-3">{u.email}</div></td>
                    <td className="py-3">{u.city || "-"}</td>
                    <td className="py-3 capitalize">{u.role}</td>
                    <td className={`py-3 ${u.is_banned || u.is_suspended ? "text-bad-fg" : "text-ink-3"}`}>{status(u)}</td>
                    <td className="py-3" data-testid={`admin-user-badges-${u._id}`}>
                      <span className="flex flex-wrap gap-1.5">
                        {u.verified && <VerifiedBadge />}
                        {u.id_checked && <IdCheckedBadge />}
                        {(u.tiers || []).map((t) => <TierBadge key={t} tier={t} />)}
                        {!u.verified && !u.id_checked && !(u.tiers || []).length && <span className="text-ink-3">-</span>}
                      </span>
                    </td>
                    <td className="py-3 text-right text-ink-3">{u.created_at ? formatDate(u.created_at) : "-"}</td>
                    <td className="py-3 pl-4">{actions(u)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {state.data?.total > list.length && <p className="mt-3 text-sm text-ink-3">Showing {list.length} of {state.data.total}. Search to narrow down.</p>}
        </Async>
      </div>
    </SectionCard>
  );
}

/* ---------- overview ---------- */
function Overview({ stats, ask, onChanged, goto }) {
  const s = stats.data;
  const tiles = s && [
    ["Users", s.total_users], ["Active auctions", s.active_auctions],
    ["Listings awaiting review", s.pending_listings, true], ["ID checks waiting", s.pending_verifications, true],
    ["Bids placed", s.total_bids], ["Completed sales", s.total_transactions],
    ["Total sales value", formatCAD(s.total_gmv)], ["Open reports", s.pending_reports, true],
    ["Platform fee", s.platform_revenue > 0 ? formatCAD(s.platform_revenue) : "Free"],
  ];
  const [queue, reloadQ] = useLoad(async () => (await axios.get(`${API}/admin/listings`, { params: { status: "pending", limit: 4 } })).data, []);
  const [reports, reloadR] = useLoad(async () => (await axios.get(`${API}/admin/reports`, { params: { limit: 3 } })).data, []);
  const a = useListingActions(async () => { await reloadQ(); onChanged(); }, ask);
  const ql = queue.data?.listings || [];
  const rl = reports.data?.reports || [];
  return (
    <>
      <Async state={stats} retry={onChanged}>
        <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
          {tiles?.map(([k, v, hot]) => (
            <div key={k} className="rounded-2xl border border-line bg-card px-4 py-4 sm:px-5 sm:py-[18px]">
              <div className="text-[13px] text-ink-3">{k}</div>
              <div className={`mt-1.5 font-mono text-2xl font-semibold sm:text-[28px] ${hot && v ? "text-red-text" : ""}`} data-testid={`stat-${k.toLowerCase().replace(/\s+/g, "-")}`}>{v}</div>
            </div>
          ))}
        </div>
      </Async>
      <div className="mt-7 grid items-start gap-5 xl:grid-cols-[1.5fr_1fr]">
        <SectionCard title="Listings to review" aside={<button type="button" onClick={() => goto("listings")} className="text-[13px] font-semibold hover:text-red-text">All {queue.data?.total ?? ""} &rarr;</button>}>
          <div className="mt-3">
            <Async state={queue} retry={reloadQ} empty={!queue.loading && !ql.length ? <EmptyState title="Queue is clear" description="No listings are waiting for review." /> : null}>
              {ql.map((l) => <ListingRow key={l._id} l={l} busy={a.busy} onApprove={a.approve} onReject={a.reject} onDelete={a.remove} />)}
            </Async>
          </div>
        </SectionCard>
        <SectionCard title="Reports" aside={<button type="button" onClick={() => goto("reports")} className="text-[13px] font-semibold hover:text-red-text">{reports.data?.total ?? 0} open &rarr;</button>}>
          <div className="mt-3 flex flex-col gap-3">
            <Async state={reports} retry={reloadR} empty={!reports.loading && !rl.length ? <p className="text-sm text-ink-3">No open reports.</p> : null}>
              {rl.map((r) => <ReportItem key={r._id} r={r} />)}
            </Async>
          </div>
        </SectionCard>
      </div>
    </>
  );
}

/* ---------- landing page ---------- */
/** Small picture of each first screen, made from the photos the real ones use. */
function LandingThumb({ style }) {
  const line = (w, c = "bg-white") => <span className={`block h-2.5 rounded-full ${c}`} style={{ width: w }} />;
  if (style === "red") return (
    <div className="relative h-full bg-[#E31B23] p-5"><div className="flex w-2/5 flex-col gap-2 pt-6">{line("100%")}{line("70%")}<span className="mt-2 h-5 rounded-md bg-[#FFF6F2]" /></div>
      <img src="/cutouts/bike.webp" alt="" className="absolute bottom-3 right-3 w-[48%]" /></div>
  );
  if (style === "stage") return (
    <div className="flex h-full flex-col gap-3 bg-[#1C0A0D] p-5">{line("45%", "bg-[#FFF3EF]")}
      <div className="grid min-h-0 flex-1 grid-cols-[3fr_2fr] overflow-hidden rounded-lg bg-[#32141A]"><img src="/images/categories/musical-instruments.jpg" alt="" className="h-full min-h-0 w-full object-cover" /><div className="flex flex-col justify-end gap-2 p-3">{line("60%", "bg-[#FFF3EF]")}<span className="h-4 rounded-md bg-[#E31B23]" /></div></div></div>
  );
  return (
    <div className="grid h-full grid-cols-2 grid-rows-[minmax(0,1fr)] bg-[#0F3D36]"><div className="flex flex-col justify-center gap-2 p-5">{line("100%")}{line("65%")}<span className="mt-2 h-5 rounded-md bg-[#FFF6F2]" /></div>
      <img src="/images/hero-false-creek.jpg" alt="" className="h-full w-full object-cover" /></div>
  );
}

function LandingPanel() {
  const [state, reload] = useLoad(async () => (await axios.get(`${API}/site/landing`)).data, []);
  const [busy, setBusy] = useState("");
  const use = async (s) => {
    setBusy(s.key);
    try {
      await axios.put(`${API}/admin/landing`, { style: s.key });
      rememberLanding(s.key);
      await reload();
      toast.success(`Visitors now see "${s.name}"`);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(""); }
  };
  return (
    <Async state={state} retry={reload}>
      <p className="mb-6 mt-0 max-w-[640px] text-[16px] text-ink-2">Choose what visitors see first on the home page. Change it whenever you like, for a season or a special sale. Your listings and everything else stay the same.</p>
      <ul className="m-0 grid list-none gap-5 p-0 md:grid-cols-2 xl:grid-cols-3">
        {LANDING_STYLES.map((s) => {
          const live = state.data?.style === s.key;
          return (
            <li key={s.key} className={`flex flex-col overflow-hidden rounded-2xl bg-card ${live ? "outline outline-[3px] outline-red" : ""}`} data-testid={`landing-${s.key}`}>
              <div className="h-[200px]" aria-hidden="true"><LandingThumb style={s.key} /></div>
              <div className="flex flex-1 flex-col p-5">
                <div className="flex items-center justify-between gap-3"><h2 className="type-small m-0">{s.name}</h2>{live && <span className="rounded-full bg-ok-bg px-3 py-1 text-[14px] font-semibold text-ok-fg">Live now</span>}</div>
                <p className="mb-5 mt-1.5 text-[15px] leading-[1.45] text-ink-2">{s.text}</p>
                <div className="mt-auto flex gap-2.5">
                  <Link to={`/?landing=${s.key}`} className={`${btnOutline} inline-flex items-center text-ink hover:text-ink`} data-testid={`preview-${s.key}`}>Preview</Link>
                  {!live && <button type="button" onClick={() => use(s)} disabled={Boolean(busy)} className={btnDark} data-testid={`use-${s.key}`}>{busy === s.key ? "Saving..." : "Use this style"}</button>}
                </div>
              </div>
            </li>
          );
        })}
      </ul>
    </Async>
  );
}

export default function AdminPanel() {
  const [params, setParams] = useSearchParams();
  const raw = params.get("section");
  const section = ADMIN_SECTIONS.some(([k]) => k === raw) ? raw : "overview";
  const [confirm, setConfirm] = useState(null);
  const ask = useCallback((c) => setConfirm(c), []);
  const closeConfirm = useCallback(() => setConfirm(null), []);
  const goto = (key) => setParams(key === "overview" ? {} : { section: key }, { replace: true });
  const [stats, reloadStats] = useLoad(async () => (await axios.get(`${API}/admin/stats`)).data, []);
  const counts = stats.data ? { listings: stats.data.pending_listings, verifications: stats.data.pending_verifications, reports: stats.data.pending_reports } : {};

  return (
    <AdminShell section={section} onSection={goto} counts={counts}>
      {section === "overview" && <Overview stats={stats} ask={ask} onChanged={reloadStats} goto={goto} />}
      {section === "listings" && <ListingsPanel ask={ask} onChanged={reloadStats} />}
      {section === "verifications" && <VerificationsPanel ask={ask} onChanged={reloadStats} />}
      {section === "reports" && <ReportsPanel ask={ask} onChanged={reloadStats} />}
      {section === "users" && <UsersPanel ask={ask} />}
      {section === "landing" && <LandingPanel />}
      <ConfirmDialog confirm={confirm} onCancel={closeConfirm} />
    </AdminShell>
  );
}
