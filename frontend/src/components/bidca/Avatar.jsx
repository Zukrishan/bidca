/**
 * Avatar - a person's picture, or their initials on a neutral circle when they have none.
 * Props: user ({ avatar_url, display_name, full_name } or any object with those fields; null shows "?"),
 *        size (px, default 36), className.
 * Initials come from the public name (display name when set, else full name).
 */
import React from "react";

export const initialsOf = (name) =>
  (name || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join("") || "?";

export default function Avatar({ user, size = 36, className = "" }) {
  const name = (user?.display_name || user?.full_name || "").trim();
  const style = { width: size, height: size, fontSize: Math.max(11, Math.round(size * 0.38)) };
  if (user?.avatar_url) {
    return (
      <img
        src={user.avatar_url}
        alt=""
        style={style}
        className={`flex-none rounded-full bg-wash object-cover ${className}`}
        data-testid="avatar-image"
      />
    );
  }
  return (
    <span
      aria-hidden="true"
      style={style}
      className={`inline-flex flex-none select-none items-center justify-center rounded-full bg-wash font-bold text-ink-2 ${className}`}
      data-testid="avatar-initials"
    >
      {initialsOf(name)}
    </span>
  );
}
