import type { ReactNode } from "react";
import { AlertCircle, CheckCircle2, Info, type LucideIcon } from "lucide-react";

type Accent = "indigo" | "emerald" | "amber" | "rose" | "sky" | "slate";

const ACCENT_ICON_MAP: Record<Accent, string> = {
  indigo: "bg-indigo-500/15 text-indigo-400 ring-indigo-500/30",
  emerald: "bg-emerald-500/15 text-emerald-400 ring-emerald-500/30",
  amber: "bg-amber-500/15 text-amber-400 ring-amber-500/30",
  rose: "bg-rose-500/15 text-rose-400 ring-rose-500/30",
  sky: "bg-sky-500/15 text-sky-400 ring-sky-500/30",
  slate: "bg-slate-500/15 text-slate-300 ring-slate-500/30",
};

const BADGE_MAP: Record<Accent, string> = {
  indigo: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
  emerald: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  amber: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  rose: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  sky: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  slate: "bg-slate-700/50 text-slate-300 border-slate-600/60",
};

export function PageHeader({
  title,
  description,
  icon: Icon,
  badge,
  actions,
}: {
  title: string;
  description: string;
  icon: LucideIcon;
  badge?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-col gap-4 border-b border-slate-800/80 pb-5 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-start gap-3.5">
        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-400 ring-1 ring-indigo-500/30">
          <Icon className="h-5 w-5" />
        </div>
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl font-semibold tracking-tight text-slate-100 sm:text-2xl">
              {title}
            </h1>
            {badge ? (
              <span className="rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-0.5 text-xs font-medium text-indigo-300">
                {badge}
              </span>
            ) : null}
          </div>
          <p className="mt-1 text-sm text-slate-400">{description}</p>
        </div>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function StatCard({
  label,
  value,
  subtext,
  icon: Icon,
  accent = "indigo",
}: {
  label: string;
  value: string | number;
  subtext?: string;
  icon: LucideIcon;
  accent?: Accent;
}) {
  return (
    <div className="group rounded-2xl border border-slate-800/90 bg-slate-900/70 p-5 shadow-sm transition-colors hover:border-slate-700/90 hover:bg-slate-900">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
            {label}
          </p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-slate-100">
            {value}
          </p>
          {subtext ? (
            <p className="mt-1.5 text-xs text-slate-400">{subtext}</p>
          ) : null}
        </div>
        <div
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ring-1 ${ACCENT_ICON_MAP[accent]}`}
        >
          <Icon className="h-5 w-5" />
        </div>
      </div>
    </div>
  );
}

export function SectionCard({
  title,
  subtitle,
  icon: Icon,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  icon?: LucideIcon;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="rounded-2xl border border-slate-800/90 bg-slate-900/60 shadow-sm">
      <div className="flex flex-col gap-3 border-b border-slate-800/80 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2.5">
          {Icon ? (
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-800 text-slate-300">
              <Icon className="h-4 w-4" />
            </span>
          ) : null}
          <div>
            <h2 className="text-base font-semibold text-slate-100">{title}</h2>
            {subtitle ? (
              <p className="text-xs text-slate-400">{subtitle}</p>
            ) : null}
          </div>
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
      <div className="p-5">{children}</div>
    </section>
  );
}

export function Badge({
  children,
  accent = "slate",
}: {
  children: ReactNode;
  accent?: Accent;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${BADGE_MAP[accent]}`}
    >
      {children}
    </span>
  );
}

export function StatusBanner({
  message,
  variant = "info",
}: {
  message: string;
  variant?: "info" | "success" | "error";
}) {
  if (!message) return null;

  const styles = {
    info: "border-sky-500/30 bg-sky-500/10 text-sky-200",
    success: "border-emerald-500/30 bg-emerald-500/10 text-emerald-200",
    error: "border-rose-500/30 bg-rose-500/10 text-rose-200",
  }[variant];

  const Icon =
    variant === "success"
      ? CheckCircle2
      : variant === "error"
        ? AlertCircle
        : Info;

  return (
    <div
      role="status"
      className={`mb-5 flex items-center gap-2.5 rounded-xl border px-4 py-3 text-sm ${styles}`}
    >
      <Icon className="h-4 w-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
}: {
  icon: LucideIcon;
  title: string;
  description: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 bg-slate-950/40 px-6 py-10 text-center">
      <div className="flex h-11 w-11 items-center justify-center rounded-full bg-slate-800/80 text-slate-400">
        <Icon className="h-5 w-5" />
      </div>
      <p className="mt-3 text-sm font-medium text-slate-200">{title}</p>
      <p className="mt-1 max-w-md text-xs text-slate-400">{description}</p>
    </div>
  );
}
