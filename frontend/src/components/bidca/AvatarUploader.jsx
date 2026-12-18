/**
 * AvatarUploader - upload, change or remove the signed-in user's profile picture (optional; initials show when none).
 * Reads and refreshes the user through useAuth(). Allowed: JPG, PNG or WEBP up to 5 MB.
 * Props: compact (bool, smaller layout for the welcome page).
 */
import React, { useRef, useState } from "react";
import axios from "axios";
import { toast } from "sonner";
import { useAuth, API, formatApiErrorDetail, uploadImage } from "../../App";
import Avatar from "./Avatar";

const TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_BYTES = 5 * 1024 * 1024;

export default function AvatarUploader({ compact = false }) {
  const { user, refreshUser } = useAuth();
  const inputRef = useRef(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const save = async (url) => {
    await axios.put(`${API}/users/me`, { avatar_url: url });
    await refreshUser();
  };

  const onPick = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setError("");
    if (!TYPES.includes(file.type)) return setError("Use a JPG, PNG or WEBP image.");
    if (file.size > MAX_BYTES) return setError("That image is over 5 MB. Choose a smaller one.");
    setBusy(true);
    try {
      const url = await uploadImage(file);
      await save(url);
      toast.success("Profile picture saved");
    } catch (err) {
      setError(formatApiErrorDetail(err.response?.data?.detail) || "Could not upload that image. Try again.");
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    setError("");
    setBusy(true);
    try {
      await save("");
      toast.success("Profile picture removed");
    } catch (err) {
      setError(formatApiErrorDetail(err.response?.data?.detail) || "Could not remove the picture. Try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-4" data-testid="avatar-uploader">
      <Avatar user={user} size={compact ? 56 : 72} />
      <div className="min-w-0">
        <input ref={inputRef} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" tabIndex={-1}
          aria-label="Choose a profile picture" onChange={onPick} data-testid="avatar-file" />
        <div className="flex flex-wrap gap-2.5">
          <button type="button" disabled={busy} onClick={() => inputRef.current?.click()} data-testid="avatar-upload"
            className="h-10 rounded-full border border-line-strong px-4 text-sm font-semibold hover:bg-surface disabled:opacity-50">
            {busy ? "Working..." : user?.avatar_url ? "Change picture" : "Upload a picture"}
          </button>
          {user?.avatar_url && (
            <button type="button" disabled={busy} onClick={remove} data-testid="avatar-remove"
              className="h-10 rounded-full px-4 text-sm font-semibold text-ink-2 underline hover:text-ink disabled:opacity-50">
              Remove
            </button>
          )}
        </div>
        <p className="mt-2 text-[13px] text-ink-3">Optional. JPG, PNG or WEBP, up to 5 MB.</p>
        {error && <p role="alert" className="mt-1.5 text-[13px] font-medium text-red-text" data-testid="avatar-error">{error}</p>}
      </div>
    </div>
  );
}
