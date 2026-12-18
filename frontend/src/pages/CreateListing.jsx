import React, { useState, useEffect, useMemo, useRef, useCallback } from "react";
import { useNavigate, useParams, Link } from "react-router-dom";
import axios from "axios";
import { toast } from "sonner";
import { Lock, ShieldAlert, Plus, X, ImageOff, ChevronLeft, ChevronRight, AlertTriangle } from "lucide-react";
import { useAuth, API, formatApiErrorDetail, formatCAD, uploadImage } from "../App";
import Navbar from "../components/layout/Navbar";
import Footer from "../components/layout/Footer";
import Field from "../components/bidca/Field";
import Spinner from "../components/bidca/Spinner";
import EmptyState from "../components/bidca/EmptyState";
import Countdown from "../components/bidca/Countdown";
import { EXCHANGE_OPTIONS } from "../components/bidca/ExchangeMethods";

import usePageTitle from "../hooks/usePageTitle";
const CONDITIONS = [
  ["new", "New"], ["like_new", "Like new"], ["good", "Good"], ["fair", "Fair"], ["poor", "Poor"],
];
const DURATIONS = [1, 3, 5, 7, 10];
const TITLE_MAX = 120;
const DESC_MAX = 5000;
const DESC_MIN_HINT = 30;
const MAX_PHOTOS = 10;
const FORMATS = [
  ["auction", "Auction", "Highest bid wins"],
  ["auction_bin", "Auction + Buy It Now", "Or sell instantly"],
  ["fixed_price", "Buy It Now", "Fixed price"],
];

const legend = "mb-1.5 p-0 font-display text-[22px] font-bold tracking-[-0.02em]";

function Money({ label, hint, error, value, onChange, disabled, required, id }) {
  return (
    <Field label={label} id={id} hint={hint} error={error} required={required}>
      {(p) => (
        <span className={`flex h-[50px] items-center gap-1.5 rounded-xl border px-3.5 ${error ? "border-bad-fg" : "border-line-strong"} ${disabled ? "bg-surface" : "bg-white focus-within:border-ink focus-within:ring-1 focus-within:ring-ink"}`}>
          <span className="font-mono text-ink-3">$</span>
          <input {...p} type="number" min="0" step="0.01" inputMode="decimal" value={value} onChange={onChange} disabled={disabled}
            className="min-w-0 flex-1 border-0 bg-transparent font-mono text-base outline-none disabled:text-ink-3" />
        </span>
      )}
    </Field>
  );
}

export default function CreateListing({ mode = "create" }) {
  usePageTitle(mode === "edit" ? "Edit listing" : "Sell an item");
  const isEdit = mode === "edit";
  const { id } = useParams();
  const { user, loading: authLoading } = useAuth();
  const navigate = useNavigate();

  const [categories, setCategories] = useState({});
  const [cities, setCities] = useState([]);
  const [images, setImages] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(isEdit);
  const [loadError, setLoadError] = useState("");
  const [errors, setErrors] = useState({});
  const [listing, setListing] = useState(null);
  const [confirmEnd, setConfirmEnd] = useState(false);
  const [fieldDefs, setFieldDefs] = useState({});
  const [attrs, setAttrs] = useState({});
  const [exchange, setExchange] = useState([]);
  const [quota, setQuota] = useState(null);
  const [dup, setDup] = useState(null);
  const [dragFrom, setDragFrom] = useState(null);
  const [dragOver, setDragOver] = useState(null);
  const [announce, setAnnounce] = useState("");
  const prefilled = useRef(false);

  const [f, setF] = useState({
    title: "", category: "", subcategory: "", description: "", condition: "",
    city: "", listing_type: "auction", starting_bid: "", reserve_price: "", buy_it_now_price: "",
    duration_days: 7, accepts_best_offer: false,
  });
  const set = (k) => (e) => setF((p) => ({ ...p, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));
  const setVal = (k, v) => setF((p) => ({ ...p, [k]: v }));

  // Selling needs a confirmed email (the server enforces it). The ID check only earns the "ID checked" badge.
  const canSell = user?.email_verified !== false;
  const idChecked = !!user?.verification_badge;
  const bids = listing?.bid_count || 0;
  const locked = isEdit && bids > 0;
  const isDraft = isEdit && listing?.status === "draft";
  const isNew = !isEdit || isDraft; // goes through submission (limit, duplicate check)

  useEffect(() => {
    axios.get(`${API}/categories`).then((r) => setCategories(r.data.categories || {})).catch(() => {});
    axios.get(`${API}/categories/fields`).then((r) => setFieldDefs(r.data.fields || {})).catch(() => {});
    axios.get(`${API}/cities`).then((r) => setCities(r.data.cities || [])).catch(() => {});
  }, []);

  const loadQuota = useCallback(() => {
    if (!user) return;
    axios.get(`${API}/listings/me/quota`).then((r) => setQuota(r.data)).catch(() => {});
  }, [user]);
  useEffect(() => { loadQuota(); }, [loadQuota]);

  useEffect(() => {
    if (!isEdit) {
      if (user?.city) setF((p) => (p.city ? p : { ...p, city: user.city }));
      // Start from the seller's preferred exchange methods, once
      if (user && !prefilled.current) {
        prefilled.current = true;
        const pref = (user.preferred_exchange || []).filter((m) => EXCHANGE_OPTIONS.some((o) => o.value === m));
        if (pref.length) setExchange(pref);
      }
      return;
    }
    if (authLoading) return;
    let alive = true;
    (async () => {
      try {
        const { data } = await axios.get(`${API}/listings/${id}`);
        if (!alive) return;
        if (!user || (data.seller_id !== user._id && user.role !== "admin")) {
          setLoadError("Only the seller can edit this listing.");
        } else if (!["draft", "pending", "active", "rejected"].includes(data.status)) {
          setLoadError("This listing can no longer be edited.");
        } else {
          setListing(data);
          setImages(data.images || []);
          setExchange(data.exchange_methods || []);
          setAttrs(data.attributes || {});
          const draft = data.status === "draft";
          setF({
            title: data.title || "", category: data.category || "", subcategory: data.subcategory || "",
            description: data.description || "", condition: data.condition || "good", city: data.city || "",
            listing_type: data.listing_type || "auction",
            starting_bid: (draft && !Number(data.starting_bid) ? "" : data.starting_bid) ?? "",
            reserve_price: data.reserve_price ?? "",
            buy_it_now_price: data.buy_it_now_price ?? "", duration_days: data.duration_days || 7,
            accepts_best_offer: !!data.accepts_best_offer,
          });
        }
      } catch (e) {
        if (alive) setLoadError(e.response?.status === 404 ? "Listing not found." : "Could not load this listing.");
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, [isEdit, id, user, authLoading]);

  const handleUpload = async (e) => {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    if (!files.length) return;
    if (images.length + files.length > MAX_PHOTOS) { toast.error(`You can add up to ${MAX_PHOTOS} photos`); return; }
    setUploading(true);
    try {
      const done = [];
      for (const file of files) {
        try { done.push(await uploadImage(file, "listing")); }
        catch (err) { toast.error(`${file.name}: ${formatApiErrorDetail(err.response?.data?.detail) || "upload failed"}`); }
      }
      if (done.length) setImages((p) => [...p, ...done.filter((u) => !p.includes(u))]);
    } finally { setUploading(false); }
  };

  const moveImage = (from, to) => {
    if (from === to || to < 0 || to >= images.length) return;
    setImages((p) => {
      const n = [...p];
      const [m] = n.splice(from, 1);
      n.splice(to, 0, m);
      return n;
    });
    setAnnounce(`Photo moved to position ${to + 1}${to === 0 ? ". It is now the cover photo" : ""}`);
  };
  const endDrag = () => { setDragFrom(null); setDragOver(null); };

  const defs = useMemo(() => (f.category ? fieldDefs[f.category] || [] : []), [f.category, fieldDefs]);
  const setAttr = (k) => (e) => setAttrs((p) => ({ ...p, [k]: e.target.value }));
  const attrPayload = () => {
    const out = {};
    defs.forEach((d) => {
      const v = attrs[d.key];
      if (v === undefined || v === null || String(v).trim() === "") return;
      out[d.key] = d.type === "number" ? Number(v) : String(v).trim();
    });
    return out;
  };
  const missing = useMemo(() => {
    const m = [];
    if (!f.title.trim()) m.push("Title");
    if (!f.category) m.push("Category");
    if (!f.description.trim()) m.push("Description");
    if (!f.condition) m.push("Condition");
    if (!f.city) m.push("City");
    defs.forEach((d) => { if (d.required && String(attrs[d.key] ?? "").trim() === "") m.push(d.label); });
    return m;
  }, [f.title, f.category, f.description, f.condition, f.city, defs, attrs]);

  const validate = () => {
    const er = {};
    if (!f.title.trim()) er.title = "Add a title";
    if (!f.category) er.category = "Choose a category";
    if (!f.description.trim()) er.description = "Describe the item";
    if (!f.condition) er.condition = "Choose a condition";
    if (!f.city) er.city = "Choose the city where the item is";
    if (images.length === 0) er.images = "Add at least one photo";
    if (exchange.length === 0) er.exchange = "Choose at least one way to exchange the item";
    defs.forEach((d) => {
      const raw = String(attrs[d.key] ?? "").trim();
      if (!raw) { if (d.required) er[`attr_${d.key}`] = `Enter the ${d.label.toLowerCase()}`; return; }
      if (d.type === "number") {
        const n = Number(raw);
        if (Number.isNaN(n)) er[`attr_${d.key}`] = "Enter a number";
        else if (d.integer && !Number.isInteger(n)) er[`attr_${d.key}`] = "Enter a whole number";
        else if ((d.min != null && n < d.min) || (d.max != null && n > d.max)) er[`attr_${d.key}`] = `Enter a value between ${d.min} and ${d.max}`;
      }
    });
    const start = parseFloat(f.starting_bid);
    const reserve = parseFloat(f.reserve_price);
    const bin = parseFloat(f.buy_it_now_price);
    if (f.listing_type !== "fixed_price") {
      if (!start || start <= 0) er.starting_bid = "Enter a starting bid";
      if (f.reserve_price !== "" && reserve < (start || 0)) er.reserve_price = "Reserve must be at least the starting bid";
    }
    if (f.listing_type === "fixed_price" && (!bin || bin <= 0)) er.buy_it_now_price = "Enter a price";
    if (f.listing_type === "auction_bin") {
      if (!bin) er.buy_it_now_price = "Enter a Buy It Now price";
      else if (bin <= (start || 0)) er.buy_it_now_price = "Must be higher than the starting bid";
    }
    setErrors(er);
    return Object.keys(er).length === 0;
  };

  const buildPayload = () => {
    const isFixed = f.listing_type === "fixed_price";
    const payload = {
      title: f.title.trim(), category: f.category, subcategory: f.subcategory || null,
      description: f.description.trim(), condition: f.condition, city: f.city, images,
      exchange_methods: exchange, attributes: attrPayload(),
      accepts_best_offer: isFixed ? f.accepts_best_offer : false,
    };
    if (!locked) {
      Object.assign(payload, {
        listing_type: f.listing_type,
        starting_bid: isFixed ? parseFloat(f.buy_it_now_price) : parseFloat(f.starting_bid),
        reserve_price: !isFixed && f.reserve_price !== "" ? parseFloat(f.reserve_price) : null,
        buy_it_now_price: f.buy_it_now_price !== "" ? parseFloat(f.buy_it_now_price) : null,
        duration_days: Number(f.duration_days),
      });
      if (isFixed) payload.reserve_price = null;
    }
    return payload;
  };

  const send = async () => {
    setSaving(true);
    try {
      const payload = buildPayload();
      if (isDraft) {
        await axios.put(`${API}/listings/${id}`, payload);
        await axios.post(`${API}/listings/${id}/submit`);
        toast.success("Submitted for review");
      } else if (isEdit) {
        const { data } = await axios.put(`${API}/listings/${id}`, payload);
        toast.success(data.requires_reapproval ? "Saved. It will be reviewed again before going live." : "Changes saved");
      } else {
        payload.province = "British Columbia";
        await axios.post(`${API}/listings`, payload);
        toast.success("Submitted for review");
      }
      navigate("/seller");
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not save the listing");
      loadQuota();
    } finally { setSaving(false); }
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!validate()) { toast.error("Please fix the highlighted fields"); return; }
    if (isNew) {
      // Warn about a near-identical listing before submitting; the seller decides
      try {
        const { data } = await axios.post(`${API}/listings/duplicate-check`, {
          title: f.title.trim(), images, exclude_id: isDraft ? id : null,
        });
        if (data.duplicate) { setDup(data.match); return; }
      } catch (err) { /* the server still checks on submit */ }
    }
    await send();
  };

  const saveDraft = async () => {
    if (!f.title.trim()) {
      setErrors((p) => ({ ...p, title: "Add a title to save a draft" }));
      toast.error("Add a title to save a draft");
      return;
    }
    const isFixed = f.listing_type === "fixed_price";
    const num = (v) => (v === "" || Number.isNaN(parseFloat(v)) ? undefined : parseFloat(v));
    const payload = {
      title: f.title.trim(), category: f.category || (isDraft ? "" : undefined),
      subcategory: f.subcategory || null, description: f.description, city: f.city || undefined,
      condition: f.condition || undefined, images, exchange_methods: exchange, attributes: attrPayload(),
      listing_type: f.listing_type, duration_days: Number(f.duration_days),
      accepts_best_offer: isFixed ? f.accepts_best_offer : false,
      starting_bid: isFixed ? num(f.buy_it_now_price) : num(f.starting_bid),
      reserve_price: isFixed ? undefined : num(f.reserve_price),
      buy_it_now_price: num(f.buy_it_now_price),
    };
    setSaving(true);
    try {
      if (isDraft) await axios.put(`${API}/listings/${id}`, payload);
      else await axios.post(`${API}/listings/draft`, payload);
      toast.success("Draft saved. Find it under Drafts on your seller dashboard.");
      navigate("/seller");
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not save the draft");
    } finally { setSaving(false); }
  };

  const endEarly = async () => {
    setSaving(true);
    try {
      await axios.post(`${API}/listings/${id}/end`);
      toast.success("Listing ended");
      navigate("/seller");
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not end the listing");
      setConfirmEnd(false);
    } finally { setSaving(false); }
  };

  const previewPrice = useMemo(() => {
    if (f.listing_type === "fixed_price") return parseFloat(f.buy_it_now_price) || 0;
    return listing?.current_bid ?? (parseFloat(f.starting_bid) || 0);
  }, [f, listing]);
  const previewEnd = useMemo(() => {
    if (isEdit && listing?.end_time) return listing.end_time;
    return new Date(Date.now() + Number(f.duration_days) * 86400000).toISOString();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isEdit, listing, f.duration_days]);

  const page = (children) => (
    <div className="flex min-h-screen flex-col bg-white">
      <Navbar />
      <main className="flex-1">{children}</main>
      <Footer />
    </div>
  );

  if (loading || (isEdit && authLoading)) return page(<div className="flex justify-center py-32"><Spinner size={28} /></div>);
  if (loadError)
    return page(
      <div className="mx-auto max-w-[1280px] px-5 py-20 sm:px-8">
        <EmptyState title={loadError} action={<Link to="/seller" className="font-semibold underline">Back to your listings</Link>} />
      </div>
    );

  const canEnd = isEdit && listing?.status === "active" && bids === 0;
  const subs = f.category ? categories[f.category] || [] : [];
  const lockHint = locked ? "Locked after first bid" : undefined;
  const sections = ["Photos", "Details", "Pricing", "Exchange"];
  const exempt = quota?.exempt;
  const atLimit = !!quota && !exempt && quota.remaining === 0;
  const blockedByLimit = isNew && atLimit;

  return page(
    <>
      <div className="mx-auto max-w-[1280px] px-5 pt-8 sm:px-8 sm:pt-10">
        <h1 className="m-0 font-display text-[34px] font-extrabold tracking-[-0.03em] sm:text-[44px]" data-testid="create-listing-title">
          {isDraft ? "Finish your draft" : isEdit ? "Edit listing" : "Sell an item"}
        </h1>
        {quota && !exempt && isNew && (
          <p className={`mb-0 mt-3 text-sm ${atLimit ? "font-semibold text-bad-fg" : "text-ink-2"}`} data-testid="quota-text" role="status">
            {atLimit && <AlertTriangle size={15} className="mr-1.5 inline align-[-2px]" aria-hidden="true" />}
            {quota.used} of {quota.limit} listings used this month
            {atLimit ? `. You can list again on ${quota.resets_on}.` : ""}
          </p>
        )}
        <ol className="m-0 mt-5 flex list-none flex-wrap gap-2 p-0 text-sm">
          {sections.map((s, i) => (
            <li key={s}>
              <a href={`#sec-${s.toLowerCase()}`} className="flex items-center gap-2 rounded-full bg-wash py-2 pl-2 pr-3.5 text-ink-2 hover:text-ink">
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-ink font-mono text-xs text-white">{i + 1}</span>{s}
              </a>
            </li>
          ))}
        </ol>

        {isEdit && locked && (
          <div className="mt-5 flex items-start gap-3 rounded-[14px] bg-warn-bg p-4 text-sm leading-relaxed text-warn-fg" data-testid="lock-banner">
            <Lock size={20} className="mt-0.5 flex-none" aria-hidden="true" />
            <div>
              <strong>This listing has {bids} {bids === 1 ? "bid" : "bids"} — prices and duration are locked.</strong>{" "}
              Changing the title, description, photos or category sends it back for a quick review.
            </div>
          </div>
        )}
        {isNew && !canSell && (
          <div className="mt-5 flex items-start gap-3 rounded-[14px] bg-warn-bg p-4 text-sm leading-relaxed text-warn-fg" data-testid="verify-banner">
            <ShieldAlert size={20} className="mt-0.5 flex-none" aria-hidden="true" />
            <div>
              <strong>Confirm your email to sell.</strong> You can fill this in and save a draft now. Use the link we emailed you, then submit it for review.
            </div>
          </div>
        )}
      </div>

      <div className="mx-auto flex max-w-[1280px] flex-wrap items-start gap-12 px-5 pb-[72px] pt-8 sm:px-8">
        <form onSubmit={submit} noValidate className="flex min-w-0 flex-[999_1_600px] flex-col gap-10">
          <fieldset id="sec-photos" className="m-0 border-0 p-0">
            <legend className={legend}>Photos</legend>
            <p className="m-0 mb-4 text-sm text-ink-2">
              Up to {MAX_PHOTOS}. The first photo is your cover. Drag photos to reorder them, or use the arrow buttons. JPG, PNG, WEBP or GIF.
            </p>
            <div className="grid grid-cols-3 gap-3 sm:grid-cols-5" data-testid="photo-grid">
              {images.map((src, i) => (
                <div key={src} data-testid={`photo-${i}`} draggable
                  onDragStart={(e) => { setDragFrom(i); e.dataTransfer.effectAllowed = "move"; try { e.dataTransfer.setData("text/plain", String(i)); } catch (err) { /* some browsers refuse */ } }}
                  onDragOver={(e) => { if (dragFrom === null) return; e.preventDefault(); e.dataTransfer.dropEffect = "move"; if (dragOver !== i) setDragOver(i); }}
                  onDrop={(e) => { e.preventDefault(); if (dragFrom !== null) moveImage(dragFrom, i); endDrag(); }}
                  onDragEnd={endDrag}
                  className={`relative aspect-square cursor-grab overflow-hidden rounded-[14px] bg-wash ${dragFrom === i ? "opacity-40" : ""} ${dragOver === i && dragFrom !== i ? "ring-2 ring-ink" : ""}`}>
                  <img src={src} alt={`Photo ${i + 1}${i === 0 ? ", cover" : ""}`} draggable={false} className="h-full w-full object-cover" />
                  {i === 0 && <span className="absolute left-2 top-2 rounded-full bg-white px-2.5 py-1 text-xs font-semibold" data-testid="cover-label">Cover</span>}
                  <button type="button" aria-label={`Remove photo ${i + 1}`} onClick={() => setImages(images.filter((_, j) => j !== i))}
                    className="absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-full bg-ink text-white"><X size={14} aria-hidden="true" /></button>
                  <div className="absolute inset-x-0 bottom-0 flex justify-between p-1.5">
                    <button type="button" aria-label={`Move photo ${i + 1} left`} data-testid={`move-left-${i}`} disabled={i === 0} onClick={() => moveImage(i, i - 1)}
                      className="flex h-8 w-8 items-center justify-center rounded-full bg-white/95 text-ink shadow disabled:opacity-30"><ChevronLeft size={16} aria-hidden="true" /></button>
                    <button type="button" aria-label={`Move photo ${i + 1} right`} data-testid={`move-right-${i}`} disabled={i === images.length - 1} onClick={() => moveImage(i, i + 1)}
                      className="flex h-8 w-8 items-center justify-center rounded-full bg-white/95 text-ink shadow disabled:opacity-30"><ChevronRight size={16} aria-hidden="true" /></button>
                  </div>
                </div>
              ))}
              {images.length < MAX_PHOTOS && (
                <label className={`flex aspect-square cursor-pointer flex-col items-center justify-center gap-1.5 rounded-[14px] border-[1.5px] border-dashed border-line-strong bg-surface text-[13px] text-ink-2 focus-within:ring-2 focus-within:ring-ink ${uploading ? "pointer-events-none opacity-60" : "hover:border-ink"}`}>
                  <input type="file" accept="image/*" multiple className="sr-only" onChange={handleUpload} disabled={uploading} data-testid="photo-input" />
                  <Plus size={22} aria-hidden="true" />{uploading ? "Uploading..." : "Add photo"}
                </label>
              )}
            </div>
            <p className="sr-only" role="status" aria-live="polite">{announce}</p>
            {errors.images && <p className="mt-2 text-sm text-bad-fg" role="alert">{errors.images}</p>}
          </fieldset>

          <fieldset id="sec-details" className="m-0 flex flex-col gap-4 border-0 p-0">
            <legend className={legend}>Details</legend>
            <Field label="Title" required error={errors.title} hint={`${f.title.length} / ${TITLE_MAX}`} value={f.title} maxLength={TITLE_MAX}
              onChange={set("title")} placeholder="What are you selling?" inputClassName="h-[50px]" />
            <div className="grid gap-3 sm:grid-cols-3">
              <Field as="select" label="Category" required error={errors.category} value={f.category}
                onChange={(e) => { setF((p) => ({ ...p, category: e.target.value, subcategory: "" })); setAttrs({}); }} inputClassName="h-[50px]">
                <option value="">Select</option>
                {Object.keys(categories).map((c) => <option key={c} value={c}>{c}</option>)}
              </Field>
              <Field as="select" label="Subcategory" value={f.subcategory} onChange={set("subcategory")} disabled={!f.category || !subs.length}
                hint={!f.category ? "Choose a category first" : undefined} inputClassName="h-[50px]">
                <option value="">Select</option>
                {subs.map((s) => <option key={s} value={s}>{s}</option>)}
              </Field>
              <Field as="select" label="Condition" required error={errors.condition} value={f.condition} onChange={set("condition")} inputClassName="h-[50px]">
                <option value="">Select</option>
                {CONDITIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </Field>
            </div>
            <Field as="textarea" label="Description" required error={errors.description} rows={5} value={f.description} maxLength={DESC_MAX}
              onChange={set("description")} placeholder="Condition, what's included, any flaws" inputClassName="py-3"
              hint={
                <span className="flex flex-wrap justify-between gap-x-4" data-testid="desc-counter">
                  <span>
                    {f.description.trim().length > 0 && f.description.trim().length < DESC_MIN_HINT
                      ? "A few more details help buyers decide. Try at least 30 characters."
                      : "Condition, what's included, any flaws."}
                  </span>
                  <span className="font-mono tabular-nums">{f.description.length} / {DESC_MAX}</span>
                </span>
              } />
            {defs.length > 0 && (
              <div className="rounded-[14px] border border-line p-4 sm:p-5" data-testid="category-fields">
                <h3 className="m-0 mb-3 text-sm font-semibold">{f.category} details</h3>
                <div className="grid gap-3 sm:grid-cols-2">
                  {defs.map((d) => {
                    const common = { label: d.unit ? `${d.label} (${d.unit})` : d.label, required: d.required, error: errors[`attr_${d.key}`], id: `attr-${d.key}` };
                    if (d.type === "select")
                      return (
                        <Field key={d.key} as="select" {...common} value={attrs[d.key] ?? ""} onChange={setAttr(d.key)} inputClassName="h-[50px]" data-testid={`attr-${d.key}`}>
                          <option value="">Select</option>
                          {d.options.map((o) => <option key={o} value={o}>{o}</option>)}
                        </Field>
                      );
                    return (
                      <Field key={d.key} {...common} type={d.type === "number" ? "number" : "text"} inputMode={d.type === "number" ? "numeric" : undefined}
                        min={d.min ?? undefined} max={d.max ?? undefined} maxLength={d.max_length} value={attrs[d.key] ?? ""}
                        hint={d.type === "number" && d.min != null && d.max != null ? `${d.min} to ${d.max}` : undefined}
                        onChange={setAttr(d.key)} inputClassName="h-[50px]" data-testid={`attr-${d.key}`} />
                    );
                  })}
                </div>
              </div>
            )}
          </fieldset>

          <fieldset id="sec-pricing" className="m-0 flex flex-col gap-4 border-0 p-0">
            <legend className={legend}>Pricing &amp; format</legend>
            <div role="radiogroup" aria-label="Format" className="grid gap-3 sm:grid-cols-3">
              {FORMATS.map(([v, title, sub]) => (
                <label key={v} className={`flex items-start gap-2.5 rounded-[14px] p-4 text-sm ${f.listing_type === v ? "border-[1.5px] border-ink" : "border border-line-strong"} ${locked ? "opacity-45" : "cursor-pointer"}`}>
                  <input type="radio" name="fmt" value={v} checked={f.listing_type === v} disabled={locked}
                    onChange={() => setVal("listing_type", v)} className="mt-0.5 accent-ink" />
                  <span><strong className="block">{title}</strong><span className="text-ink-3">{sub}</span></span>
                </label>
              ))}
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              {f.listing_type !== "fixed_price" && (
                <Money label="Starting bid" required id="starting_bid" value={f.starting_bid} onChange={set("starting_bid")}
                  disabled={locked} error={errors.starting_bid} hint={lockHint} />
              )}
              {f.listing_type !== "fixed_price" && (
                <Money label="Reserve price" id="reserve_price" value={f.reserve_price} onChange={set("reserve_price")}
                  disabled={locked} error={errors.reserve_price} hint={lockHint || "Optional. Hidden from buyers"} />
              )}
              {f.listing_type !== "auction" && (
                <Money label={f.listing_type === "fixed_price" ? "Price" : "Buy It Now price"} required={f.listing_type !== "auction"}
                  id="buy_it_now_price" value={f.buy_it_now_price} onChange={set("buy_it_now_price")} disabled={locked}
                  error={errors.buy_it_now_price} hint={lockHint || (f.listing_type === "auction_bin" ? "Above the starting bid" : undefined)} />
              )}
            </div>
            <div className="flex flex-wrap items-center gap-6">
              <label className={`flex items-center gap-2.5 text-sm font-semibold ${locked ? "opacity-45" : ""}`}>
                Duration
                <select value={f.duration_days} onChange={(e) => setVal("duration_days", Number(e.target.value))} disabled={locked}
                  className="h-11 rounded-[10px] border border-line-strong bg-white px-2.5 font-normal disabled:bg-surface">
                  {DURATIONS.map((d) => <option key={d} value={d}>{d} {d === 1 ? "day" : "days"}</option>)}
                </select>
              </label>
              {f.listing_type === "fixed_price" && (
                <label className="flex items-center gap-2.5 text-sm">
                  <input type="checkbox" checked={f.accepts_best_offer} onChange={set("accepts_best_offer")} className="h-[18px] w-[18px] accent-ink" />
                  Accept best offers
                </label>
              )}
            </div>
            <p className="m-0 text-[13px] text-ink-3">
              BidCa doesn't process payments. You and the buyer arrange payment and the exchange directly after the sale.
            </p>
          </fieldset>

          <fieldset id="sec-exchange" className="m-0 flex flex-col gap-4 border-0 p-0">
            <legend className={legend}>Where &amp; how to exchange</legend>
            <div className="grid gap-3 sm:grid-cols-3">
              <Field as="select" label="City" required error={errors.city} value={f.city} onChange={set("city")} inputClassName="h-[50px]"
                hint="Where the item is. Buyers see this on your listing.">
                <option value="">Select</option>
                {f.city && !cities.includes(f.city) && <option value={f.city}>{f.city}</option>}
                {cities.map((c) => <option key={c} value={c}>{c}</option>)}
              </Field>
            </div>
            <div role="group" aria-labelledby="exchange-legend" aria-describedby="exchange-help" data-testid="exchange-methods">
              <div id="exchange-legend" className="mb-1.5 text-sm font-semibold">How can the buyer pay and collect? <span className="text-red-text" aria-hidden="true">*</span><span className="sr-only">(choose at least one)</span></div>
              <div className="grid gap-3 sm:grid-cols-3">
                {EXCHANGE_OPTIONS.map(({ value, label, hint }) => {
                  const on = exchange.includes(value);
                  return (
                    <label key={value} className={`flex cursor-pointer items-start gap-2.5 rounded-[14px] p-4 text-sm ${on ? "border-[1.5px] border-ink" : "border border-line-strong"}`}>
                      <input type="checkbox" checked={on} data-testid={`exchange-${value}`}
                        onChange={() => setExchange((p) => (p.includes(value) ? p.filter((m) => m !== value) : [...p, value]))}
                        className="mt-0.5 h-[18px] w-[18px] flex-none accent-ink" />
                      <span><strong className="block">{label}</strong><span className="text-ink-3">{hint}</span></span>
                    </label>
                  );
                })}
              </div>
              <p id="exchange-help" className="m-0 mt-2 text-[13px] text-ink-3">
                BidCa doesn't handle payment. You and the buyer arrange it directly.
                {!isEdit && user?.preferred_exchange?.length ? " We started you off with your usual choices." : ""}
              </p>
              {errors.exchange && <p className="mt-2 text-sm font-medium text-red-text" role="alert">{errors.exchange}</p>}
            </div>
          </fieldset>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-6">
            {canEnd ? (
              <button type="button" onClick={() => setConfirmEnd(true)} disabled={saving}
                className="h-[50px] rounded-xl border border-line-strong bg-white px-5 font-semibold text-bad-fg hover:border-bad-fg">
                End listing early
              </button>
            ) : isNew ? (
              <span className="max-w-[360px] text-[13px] text-ink-3" id="submit-help">
                {missing.length > 0
                  ? `Still needed: ${missing.join(", ")}.`
                  : "An admin reviews new listings before they go live, usually within a few hours."}
              </span>
            ) : <span />}
            <div className="flex flex-wrap gap-3">
              <Link to="/seller" className="inline-flex h-[50px] items-center rounded-xl border border-line-strong px-5 font-semibold">Cancel</Link>
              {isNew && (
                <button type="button" onClick={saveDraft} disabled={saving || uploading} data-testid="save-draft"
                  className="h-[50px] rounded-xl border border-line-strong bg-white px-5 font-semibold text-ink hover:border-ink disabled:opacity-50">
                  Save draft
                </button>
              )}
              <button type="submit" data-testid="submit-listing" aria-describedby={isNew ? "submit-help" : undefined}
                disabled={saving || uploading || (isNew && (!canSell || missing.length > 0 || blockedByLimit))}
                className="h-[50px] rounded-xl bg-red px-7 text-base font-semibold text-white hover:bg-red-text disabled:opacity-50">
                {saving ? "Saving..." : isEdit && !isDraft ? "Save changes" : "Submit for review"}
              </button>
            </div>
          </div>
        </form>

        <aside className="min-w-0 max-w-full flex-[1_1_300px] lg:max-w-[360px]" aria-label="Buyer preview">
          <div className="mb-3 text-xs uppercase tracking-[0.12em] text-ink-3">Buyer preview</div>
          <div className="rounded-[18px] border border-line p-3.5">
            <div className="aspect-square overflow-hidden rounded-xl bg-wash">
              {images[0] ? <img src={images[0]} alt="" className="h-full w-full object-cover" />
                : <div className="flex h-full w-full items-center justify-center text-ink-3"><ImageOff size={28} strokeWidth={1.5} /></div>}
            </div>
            <div className="mt-3.5 font-semibold leading-snug">{f.title || "Your listing title"}</div>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="font-mono text-lg font-semibold tabular-nums">{formatCAD(previewPrice)}</span>
              {f.listing_type !== "fixed_price" && <Countdown endTime={previewEnd} tone="red" className="text-[13px]" />}
            </div>
            <div className="mt-1 text-[13px] text-ink-3">
              {[f.city, CONDITIONS.find(([v]) => v === f.condition)?.[1],
                f.buy_it_now_price && f.listing_type === "auction_bin" ? `Buy It Now ${formatCAD(parseFloat(f.buy_it_now_price))}` : null,
              ].filter(Boolean).join(" · ")}
            </div>
          </div>
          <ul className="m-0 mt-5 list-disc pl-[18px] text-[13px] leading-[1.7] text-ink-2">
            <li>Reserve stays hidden; buyers only see whether it's met.</li>
            {!idChecked && <li>Add an ID check to show the "ID checked" badge on your listings. <Link to="/verification" className="underline">Check my ID</Link></li>}
          </ul>
        </aside>
      </div>

      {dup && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4" onClick={() => setDup(null)}
          onKeyDown={(e) => e.key === "Escape" && setDup(null)}>
          <div role="dialog" aria-modal="true" aria-labelledby="dup-title" data-testid="dup-dialog" onClick={(e) => e.stopPropagation()} className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 id="dup-title" className="m-0 font-display text-xl font-bold tracking-[-0.02em]">This looks like a listing you already have</h2>
            <p className="mt-2 text-[15px] leading-relaxed text-ink-2">
              {dup.reason === "image" ? "It shares a photo with" : "It has almost the same title as"}{" "}
              <Link to={`/auctions/${dup._id}`} target="_blank" rel="noreferrer" className="font-semibold underline">{dup.title}</Link>.
              Duplicate listings can be removed during review.
            </p>
            <div className="mt-6 flex flex-wrap justify-end gap-3">
              <button type="button" autoFocus onClick={() => setDup(null)} data-testid="dup-go-back" className="h-10 rounded-[10px] border border-line-strong px-4 text-sm font-semibold">Go back</button>
              <button type="button" onClick={() => { setDup(null); send(); }} data-testid="dup-submit-anyway" className="h-10 rounded-[10px] bg-ink px-4 text-sm font-semibold text-white">Submit anyway</button>
            </div>
          </div>
        </div>
      )}

      {confirmEnd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4" onClick={() => setConfirmEnd(false)}>
          <div role="dialog" aria-modal="true" aria-label="End listing early" onClick={(e) => e.stopPropagation()} className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="m-0 font-display text-xl font-bold tracking-[-0.02em]">End this listing early?</h2>
            <p className="mt-2 text-[15px] leading-relaxed text-ink-2">It will close now and be marked unsold. You can relist it later.</p>
            <div className="mt-6 flex justify-end gap-3">
              <button type="button" onClick={() => setConfirmEnd(false)} className="h-10 rounded-[10px] border border-line-strong px-4 text-sm font-semibold">Keep listing</button>
              <button type="button" onClick={endEarly} disabled={saving} className="h-10 rounded-[10px] bg-bad-fg px-4 text-sm font-semibold text-white disabled:opacity-50">End listing</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
