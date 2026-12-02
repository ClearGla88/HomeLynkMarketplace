import { Check, ChevronDown } from "lucide-react";
import { useId } from "react";
import cx from "../lib/cx.js";
import styles from "./FormField.module.css";

function normalize(options) {
  return options.map((option) => (typeof option === "string" ? { value: option, label: option } : option));
}

/**
 * One labelled form control. `onChange` receives the value, not the event:
 * text/select/textarea -> string, checkbox -> boolean, checkboxes -> array, file -> File | null.
 */
export default function FormField({
  label,
  type = "text",
  name,
  value,
  onChange,
  options = [],
  placeholder,
  required = false,
  optional = false,
  hint,
  error,
  span,
  prefix,
  suffix,
  rows = 4,
  columns = 2,
  min,
  max,
  step,
  autoComplete,
  inputMode,
  accept,
  disabled = false,
  className,
}) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const describedBy = [hintId, errorId].filter(Boolean).join(" ") || undefined;
  const wrapper = cx(styles.field, span === 2 && styles.span2, error && styles.invalid, className);
  const errorNode = error ? (
    <p id={errorId} className={styles.error}>
      {error}
    </p>
  ) : null;

  if (type === "checkbox") {
    return (
      <div className={wrapper}>
        <label className={styles.check}>
          <input
            type="checkbox"
            name={name}
            checked={Boolean(value)}
            onChange={(event) => onChange?.(event.target.checked)}
            aria-describedby={describedBy}
            aria-invalid={error ? true : undefined}
            disabled={disabled}
          />
          <span className={styles.box} aria-hidden="true">
            <Check size={13} strokeWidth={3.5} />
          </span>
          <span className={styles.checkText}>{label}</span>
        </label>
        {errorNode}
      </div>
    );
  }

  if (type === "checkboxes") {
    const selected = Array.isArray(value) ? value : [];
    return (
      <fieldset className={cx(wrapper, styles.fieldset)} aria-describedby={describedBy}>
        <legend className={styles.label}>
          {label}
          {optional && <span className={styles.optional}>optional</span>}
        </legend>
        <div className={styles.checkGrid} style={{ "--cols": columns }}>
          {normalize(options).map((option) => {
            const checked = selected.includes(option.value);
            return (
              <label key={option.value} className={styles.check}>
                <input
                  type="checkbox"
                  name={name}
                  value={option.value}
                  checked={checked}
                  disabled={disabled}
                  onChange={(event) =>
                    onChange?.(
                      event.target.checked ? [...selected, option.value] : selected.filter((v) => v !== option.value),
                    )
                  }
                />
                <span className={styles.box} aria-hidden="true">
                  <Check size={13} strokeWidth={3.5} />
                </span>
                <span className={styles.checkText}>{option.label}</span>
              </label>
            );
          })}
        </div>
        {hint && (
          <p id={hintId} className={styles.hint}>
            {hint}
          </p>
        )}
        {errorNode}
      </fieldset>
    );
  }

  const common = {
    id,
    name,
    disabled,
    required,
    "aria-describedby": describedBy,
    "aria-invalid": error ? true : undefined,
  };

  let control;
  if (type === "select") {
    control = (
      <div className={styles.selectWrap}>
        <select {...common} className={styles.control} value={value ?? ""} onChange={(e) => onChange?.(e.target.value)}>
          {placeholder !== false && <option value="">{placeholder || "Select…"}</option>}
          {normalize(options).map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDown className={styles.chevron} size={16} aria-hidden="true" />
      </div>
    );
  } else if (type === "textarea") {
    control = (
      <textarea
        {...common}
        className={cx(styles.control, styles.textarea)}
        rows={rows}
        placeholder={placeholder}
        value={value ?? ""}
        onChange={(e) => onChange?.(e.target.value)}
      />
    );
  } else if (type === "file") {
    control = (
      <input
        {...common}
        type="file"
        accept={accept}
        className={cx(styles.control, styles.file)}
        onChange={(e) => onChange?.(e.target.files?.[0] || null)}
      />
    );
  } else {
    const input = (
      <input
        {...common}
        type={type}
        className={styles.control}
        value={value ?? ""}
        placeholder={placeholder}
        min={min}
        max={max}
        step={step}
        autoComplete={autoComplete}
        inputMode={inputMode}
        onChange={(e) => onChange?.(e.target.value)}
      />
    );
    control =
      prefix || suffix ? (
        <div className={styles.affix}>
          {prefix && <span className={styles.prefix}>{prefix}</span>}
          {input}
          {suffix && <span className={styles.suffix}>{suffix}</span>}
        </div>
      ) : (
        input
      );
  }

  return (
    <div className={wrapper}>
      {label && (
        <label htmlFor={id} className={styles.label}>
          {label}
          {optional && <span className={styles.optional}>optional</span>}
        </label>
      )}
      {control}
      {hint && (
        <p id={hintId} className={styles.hint}>
          {hint}
        </p>
      )}
      {errorNode}
    </div>
  );
}
