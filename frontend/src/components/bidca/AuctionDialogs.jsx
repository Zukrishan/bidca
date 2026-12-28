/**
 * AuctionDialogs - dialogs used on the auction page.
 * ConfirmDialog {open,onOpenChange,title,description,confirmLabel,onConfirm,busy,danger}
 * SnipeDialog {open,onOpenChange,listingId,defaultAmount,onDone}
 * OfferDialog {open,onOpenChange,listingId,price,onDone}
 * ReportDialog {open,onOpenChange,listingId}
 */
import React, { useState } from "react";
import axios from "axios";
import { toast } from "sonner";
import { API, formatApiErrorDetail } from "../../App";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "../ui/dialog";
import Field from "./Field";

const PRIMARY = "h-12 rounded-md bg-red px-6 font-semibold text-white hover:bg-red-deep disabled:opacity-60";
const GHOST = "h-12 rounded-md border border-line-strong bg-card px-6 font-semibold text-ink hover:bg-wash";

function Shell({ open, onOpenChange, title, description, children }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-[440px] rounded-2xl">
        <DialogHeader className="text-left">
          <DialogTitle className="font-display text-[28px] font-bold leading-[1.1] tracking-normal">{title}</DialogTitle>
          {description && <DialogDescription className="text-ink-2">{description}</DialogDescription>}
        </DialogHeader>
        {children}
      </DialogContent>
    </Dialog>
  );
}

const err = (e, fallback) => formatApiErrorDetail(e.response?.data?.detail) || fallback;

export function ConfirmDialog({ open, onOpenChange, title, description, confirmLabel = "Confirm", onConfirm, busy, danger }) {
  return (
    <Shell open={open} onOpenChange={onOpenChange} title={title} description={description}>
      <div className="flex flex-wrap justify-end gap-2.5">
        <button type="button" className={GHOST} onClick={() => onOpenChange(false)}>Cancel</button>
        <button type="button" className={danger ? "h-12 rounded-md bg-ink px-6 font-semibold text-on-ink disabled:opacity-60" : PRIMARY} disabled={busy} onClick={onConfirm}>{busy ? "Working..." : confirmLabel}</button>
      </div>
    </Shell>
  );
}

export function SnipeDialog({ open, onOpenChange, listingId, defaultAmount, onDone }) {
  const [amount, setAmount] = useState(defaultAmount ? String(defaultAmount) : "");
  const [minutes, setMinutes] = useState(5);
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    const max_bid = parseFloat(String(amount).replace(/,/g, ""));
    if (!(max_bid > 0)) { toast.error("Enter your maximum bid"); return; }
    setBusy(true);
    try {
      await axios.post(`${API}/listings/${listingId}/sniper-bid`, { max_bid, minutes_before_end: Number(minutes) });
      toast.success(`Snipe scheduled for ${minutes} minute${minutes > 1 ? "s" : ""} before the end`);
      onOpenChange(false); onDone?.();
    } catch (e2) { toast.error(err(e2, "Could not schedule snipe")); } finally { setBusy(false); }
  };
  return (
    <Shell open={open} onOpenChange={onOpenChange} title="Snipe at the end" description="We place your maximum bid automatically shortly before the auction closes. You can cancel it from your dashboard.">
      <form onSubmit={submit} className="space-y-4">
        <Field label="Your maximum bid ($)" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} inputClassName="font-mono" />
        <Field label="Place it" as="select" value={minutes} onChange={(e) => setMinutes(e.target.value)}>
          {[1, 2, 3, 5, 10].map((m) => <option key={m} value={m}>{m} minute{m > 1 ? "s" : ""} before the end</option>)}
        </Field>
        <div className="flex justify-end gap-2.5">
          <button type="button" className={GHOST} onClick={() => onOpenChange(false)}>Cancel</button>
          <button type="submit" className={PRIMARY} disabled={busy}>{busy ? "Scheduling..." : "Schedule snipe"}</button>
        </div>
      </form>
    </Shell>
  );
}

export function OfferDialog({ open, onOpenChange, listingId, price, onDone }) {
  const [amount, setAmount] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    const offer_amount = parseFloat(String(amount).replace(/,/g, ""));
    if (!(offer_amount > 0)) { toast.error("Enter an offer amount"); return; }
    setBusy(true);
    try {
      await axios.post(`${API}/listings/${listingId}/best-offer`, { offer_amount, message: message || null });
      toast.success("Offer sent to the seller");
      setAmount(""); setMessage(""); onOpenChange(false); onDone?.();
    } catch (e2) { toast.error(err(e2, "Could not send offer")); } finally { setBusy(false); }
  };
  return (
    <Shell open={open} onOpenChange={onOpenChange} title="Make an offer" description={`The seller can accept, decline or counter. Current price is ${price}.`}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Your offer ($)" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} inputClassName="font-mono" />
        <Field label="Message (optional)" as="textarea" rows={3} value={message} onChange={(e) => setMessage(e.target.value)} />
        <div className="flex justify-end gap-2.5">
          <button type="button" className={GHOST} onClick={() => onOpenChange(false)}>Cancel</button>
          <button type="submit" className={PRIMARY} disabled={busy}>{busy ? "Sending..." : "Send offer"}</button>
        </div>
      </form>
    </Shell>
  );
}

export function ReportDialog({ open, onOpenChange, listingId }) {
  const [reason, setReason] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    if (!reason) { toast.error("Choose a reason"); return; }
    setBusy(true);
    try {
      await axios.post(`${API}/listings/${listingId}/report`, { reason, description });
      toast.success("Report submitted. Thank you.");
      setReason(""); setDescription(""); onOpenChange(false);
    } catch (e2) { toast.error(err(e2, "Could not submit report")); } finally { setBusy(false); }
  };
  return (
    <Shell open={open} onOpenChange={onOpenChange} title="Report this listing" description="Tell us what is wrong. An admin will review it.">
      <form onSubmit={submit} className="space-y-4">
        <Field label="Reason" as="select" value={reason} onChange={(e) => setReason(e.target.value)}>
          <option value="">Select a reason</option>
          <option value="fraud">Suspected fraud</option>
          <option value="prohibited">Prohibited item</option>
          <option value="misleading">Misleading description</option>
          <option value="counterfeit">Counterfeit item</option>
          <option value="other">Other</option>
        </Field>
        <Field label="Details" as="textarea" rows={4} value={description} onChange={(e) => setDescription(e.target.value)} />
        <div className="flex justify-end gap-2.5">
          <button type="button" className={GHOST} onClick={() => onOpenChange(false)}>Cancel</button>
          <button type="submit" className={PRIMARY} disabled={busy}>{busy ? "Sending..." : "Submit report"}</button>
        </div>
      </form>
    </Shell>
  );
}
