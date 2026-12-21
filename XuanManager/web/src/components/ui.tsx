import type { ButtonHTMLAttributes, FormEvent, ReactNode } from "react";
import { formatBeijingDateTime } from "../time";

export function Button({ className = "", variant = "primary", ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost" | "danger" }) {
  return <button className={`button button--${variant} ${className}`} {...props} />;
}

export function Modal({ title, eyebrow, children, onClose, wide = false, xwide = false }: { title: string; eyebrow?: string; children: ReactNode; onClose: () => void; wide?: boolean; xwide?: boolean }) {
  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <section className={`modal ${wide ? "modal--wide" : ""} ${xwide ? "modal--xwide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <header className="modal__header">
          <div>
            {eyebrow && <span className="eyebrow">{eyebrow}</span>}
            <h2>{title}</h2>
          </div>
          <button className="icon-button" type="button" onClick={onClose} aria-label="关闭弹窗">×</button>
        </header>
        <div className="modal__body">{children}</div>
      </section>
    </div>
  );
}

export function Field({ label, hint, error, children, as = "label" }: {
  label: string;
  hint?: string;
  /** 有值时用红字替代 hint，用于即时校验提示。 */
  error?: string;
  children: ReactNode;
  as?: "label" | "div";
}) {
  // 一组按钮当控件时不能用 <label> 包，否则点击提示文字会误触第一个按钮，读屏也会并成一整块。
  const Wrapper = as;
  return (
    <Wrapper className="field">
      <span className="field__label">{label}</span>
      {children}
      {error ? <span className="field__hint is-error">{error}</span> : hint ? <span className="field__hint">{hint}</span> : null}
    </Wrapper>
  );
}

export function FormActions({ onCancel, busy, submitText = "保存", disabled }: { onCancel: () => void; busy?: boolean; submitText?: string; disabled?: boolean }) {
  return (
    <div className="form-actions">
      <Button type="button" variant="secondary" onClick={onCancel}>取消</Button>
      <Button type="submit" disabled={busy || disabled}>{busy ? "正在保存…" : submitText}</Button>
    </div>
  );
}

export function StatusPill({ status, superAdmin = false }: { status: string; superAdmin?: boolean }) {
  if (superAdmin) return <span className="pill pill--super"><i />超级管理员</span>;
  return <span className={`pill pill--${status}`}><i />{status === "enabled" ? "已启用" : "已停用"}</span>;
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="empty-state">
      <span className="empty-state__mark">◇</span>
      <strong>{title}</strong>
      <p>{description}</p>
    </div>
  );
}

export function LoadingBlock({ label = "正在读取数据" }: { label?: string }) {
  return <div className="loading-block"><span className="spinner" />{label}</div>;
}

export function PageHeader({ eyebrow, title, description, actions }: { eyebrow: string; title: string; description: string; actions?: ReactNode }) {
  return (
    <header className="page-header">
      <div>
        <span className="eyebrow">{eyebrow}</span>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {actions && <div className="page-header__actions">{actions}</div>}
    </header>
  );
}

export function Toast({ message, kind = "success", onClose }: { message: string; kind?: "success" | "error" | "warning"; onClose: () => void }) {
  return (
    <div className={`toast toast--${kind}`} role="status">
      <span>{kind === "success" ? "✓" : kind === "warning" ? "△" : "!"}</span>
      <p>{message}</p>
      <button onClick={onClose} aria-label="关闭提示">×</button>
    </div>
  );
}

export function submitGuard(handler: () => Promise<void>) {
  return (event: FormEvent) => {
    event.preventDefault();
    void handler();
  };
}

export function formatDate(value?: string | null): string {
  return formatBeijingDateTime(value, { includeYear: false, includeSeconds: false });
}
