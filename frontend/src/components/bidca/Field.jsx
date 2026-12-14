/**
 * Field - labelled form control wrapper with hint + error text and a11y wiring.
 * Props: label (string), id (string, optional; generated if omitted), hint (string), error (string),
 *        required (bool), as ("input" | "select" | "textarea"; default "input"), className (wrapper),
 *        inputClassName (control), children (for as="select": <option>s; or pass a render function
 *        (props) => node to render a custom control with the right id/aria props).
 *        All other props (type, value, onChange, placeholder, rows, ...) go to the control.
 */
import React, { useId } from "react";

const CONTROL =
  "w-full rounded-[10px] border bg-white px-3.5 text-[15px] text-ink placeholder:text-ink-3 outline-none transition-colors focus:border-ink focus:ring-1 focus:ring-ink disabled:bg-surface disabled:text-ink-3";

export default function Field({
  label,
  id,
  hint,
  error,
  required,
  as = "input",
  className = "",
  inputClassName = "",
  children,
  ...rest
}) {
  const auto = useId();
  const fieldId = id || `f-${auto}`;
  const hintId = hint && !error ? `${fieldId}-hint` : undefined;
  const errId = error ? `${fieldId}-err` : undefined;
  const describedBy = [hintId, errId].filter(Boolean).join(" ") || undefined;
  const controlProps = {
    id: fieldId,
    required,
    "aria-invalid": error ? true : undefined,
    "aria-describedby": describedBy,
    ...rest,
  };
  const cls = `${CONTROL} ${error ? "border-red-text" : "border-line-strong"} ${as === "textarea" ? "py-3" : "h-11"} ${inputClassName}`;

  let control;
  if (typeof children === "function") control = children({ ...controlProps, className: cls });
  else if (as === "select") control = <select {...controlProps} className={cls}>{children}</select>;
  else if (as === "textarea") control = <textarea {...controlProps} className={cls} />;
  else control = <input {...controlProps} className={cls} />;

  return (
    <div className={className}>
      {label && (
        <label htmlFor={fieldId} className="mb-1.5 block text-sm font-semibold text-ink">
          {label}
          {required && <span className="ml-0.5 text-red-text" aria-hidden="true">*</span>}
        </label>
      )}
      {control}
      {hint && !error && <p id={hintId} className="mt-1.5 text-[13px] text-ink-3">{hint}</p>}
      {error && <p id={errId} role="alert" className="mt-1.5 text-[13px] font-medium text-red-text">{error}</p>}
    </div>
  );
}
