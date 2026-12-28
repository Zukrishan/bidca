import React, { useEffect, useRef, useState, useCallback } from "react";
import axios from "axios";
import { toast } from "sonner";
import { IdCard, Camera, ShieldCheck } from "lucide-react";
import { useAuth, API, formatApiErrorDetail, uploadImage } from "../App";
import AppShell from "../components/layout/AppShell";
import Spinner from "../components/bidca/Spinner";
import { formatDate } from "../lib/format";

function Picker({ title, hint, Icon, file, onPick, inputId }) {
  const ref = useRef(null);
  const [preview, setPreview] = useState(null);
  useEffect(() => {
    if (!file) return setPreview(null);
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  return (
    <section className="rounded-2xl border border-line p-6">
      <h2 className="font-sans text-[17px] font-semibold">{title}</h2>
      <p className="mb-4 mt-1.5 text-sm text-ink-3">{hint}</p>
      <input ref={ref} id={inputId} type="file" accept="image/jpeg,image/png,image/webp,image/gif" className="sr-only"
        onChange={(e) => onPick(e.target.files?.[0] || null)} aria-label={title} />
      {file ? (
        <div className="flex items-center gap-3.5 rounded-lg bg-wash p-4">
          {preview && <img src={preview} alt="" className="h-16 w-16 flex-none rounded-lg object-cover" />}
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm font-semibold">{file.name}</div>
            <div className="font-mono text-[13px] text-ink-3">{(file.size / 1048576).toFixed(1)} MB</div>
          </div>
          <button type="button" onClick={() => ref.current?.click()} className="text-[13px] font-semibold underline">Replace</button>
        </div>
      ) : (
        <button type="button" onClick={() => ref.current?.click()}
          className="flex h-[188px] w-full flex-col items-center justify-center gap-2 rounded-lg border-[1.5px] border-dashed border-line-strong bg-surface text-ink-2 hover:border-ink">
          <Icon className="h-7 w-7" strokeWidth={1.6} aria-hidden="true" />
          <span className="text-sm font-semibold">Choose a photo</span>
          <span className="text-xs text-ink-3">JPG, PNG or WEBP, up to 10 MB</span>
        </button>
      )}
    </section>
  );
}

export default function Verification() {
  const { user, refreshUser } = useAuth();
  const [status, setStatus] = useState(null);
  const [loadErr, setLoadErr] = useState(false);
  const [idFile, setIdFile] = useState(null);
  const [selfie, setSelfie] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoadErr(false);
    try {
      const { data } = await axios.get(`${API}/verification/status`);
      setStatus(data);
    } catch {
      setLoadErr(true);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const submit = async (e) => {
    e.preventDefault();
    if (!idFile || !selfie) return toast.error("Please add both your government ID and a selfie");
    setBusy(true);
    try {
      const [government_id_url, selfie_url] = await Promise.all([
        uploadImage(idFile, "verification"),
        uploadImage(selfie, "verification"),
      ]);
      await axios.post(`${API}/verification/submit`, { government_id_url, selfie_url });
      toast.success("Submitted. An admin will review your documents.");
      setIdFile(null);
      setSelfie(null);
      await Promise.all([refreshUser(), load()]);
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Upload failed");
    } finally {
      setBusy(false);
    }
  };

  const vs = status?.verification_status || user?.verification_status;
  const verified = vs === "verified" || status?.verification_badge || user?.verification_badge;
  const pending = !verified && vs === "pending";
  const rejected = !verified && !pending && status?.submission?.status === "rejected";
  const submittedAt = status?.submission?.created_at;

  const steps = [["Upload documents", !verified && !pending], ["Admin review", pending], ["ID checked", verified]];

  return (
    <AppShell title="Verify your identity" subtitle="ID check">
      <div className="max-w-[1000px]">
        <p className="max-w-[620px] text-[17px] leading-relaxed text-ink-2">
          Upload a government photo ID and a selfie. An admin checks them by hand, usually within one business day. It's optional: sellers who pass get an "ID checked" badge on their profile and listings.
        </p>

        <ol className="mt-7 flex flex-wrap gap-2 text-sm">
          {steps.map(([label, on], i) => (
            <li key={label} className={`flex items-center gap-2 rounded-md py-2 pl-2 pr-3.5 ${on ? "bg-ink text-on-ink" : "bg-wash text-ink-2"}`}>
              <span className={`flex h-6 w-6 items-center justify-center rounded-full font-mono text-xs ${on ? "bg-card text-ink" : "bg-card"}`}>{i + 1}</span>
              {label}
            </li>
          ))}
        </ol>

        {!status && !loadErr && <div className="mt-10"><Spinner /></div>}
        {loadErr && (
          <div role="alert" className="mt-8 rounded-2xl bg-bad-bg p-5 text-sm text-bad-fg">
            Could not load your verification status.{" "}
            <button type="button" onClick={load} className="font-semibold underline">Retry</button>
          </div>
        )}

        {status && verified && (
          <div className="mt-8 flex items-start gap-3 rounded-2xl bg-ok-bg p-5 text-sm leading-relaxed text-ok-fg" data-testid="verify-verified">
            <ShieldCheck className="mt-0.5 h-5 w-5 flex-none" aria-hidden="true" />
            <div><strong className="mb-1 block text-[15px]">ID checked</strong>Your badge now shows on all your listings and your profile.</div>
          </div>
        )}

        {status && pending && (
          <div className="mt-8 rounded-2xl bg-warn-bg p-5 text-sm leading-relaxed text-warn-fg" data-testid="verify-pending">
            <strong className="mb-1 block text-[15px]">In review</strong>
            {submittedAt ? `Submitted ${formatDate(submittedAt)}. ` : ""}We'll email you when an admin has checked your documents.
          </div>
        )}

        {status && !verified && !pending && (
          <>
            {rejected && (
              <div role="alert" className="mt-8 rounded-2xl bg-bad-bg p-5 text-sm leading-relaxed text-bad-fg" data-testid="verify-rejected">
                <strong className="mb-1 block text-[15px]">Not approved</strong>
                We couldn't verify your last submission. Upload sharper photos where your face and ID are clearly visible, then resubmit.
              </div>
            )}
            <form onSubmit={submit} className="mt-7">
              <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                <Picker inputId="verify-id" title="Government photo ID" hint="BC driver's licence, BC Services Card or passport"
                  Icon={IdCard} file={idFile} onPick={setIdFile} />
                <Picker inputId="verify-selfie" title="Selfie holding your ID" hint="Face and ID both clearly visible, no filters"
                  Icon={Camera} file={selfie} onPick={setSelfie} />
              </div>
              <div className="mt-6 flex flex-wrap items-center justify-between gap-4">
                <p className="max-w-[520px] text-[13px] leading-relaxed text-ink-3">
                  Your documents are seen only by BidCa admins.
                </p>
                <button type="submit" disabled={busy || !idFile || !selfie} data-testid="verify-submit"
                  className="inline-flex h-[50px] items-center justify-center rounded-md bg-ink px-7 text-base font-semibold text-on-ink hover:bg-ink-2 disabled:opacity-50">
                  {busy ? "Uploading..." : rejected ? "Resubmit for review" : "Submit for review"}
                </button>
              </div>
            </form>
          </>
        )}
      </div>
    </AppShell>
  );
}
