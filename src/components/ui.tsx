import type { ReactNode } from "react";

/** 화면 머리: 작은 분류 표지(eyebrow) → 제목(초점) → 요약 숫자. */
export function PageHead({ eyebrow, title, meta, children }: { eyebrow: string; title: ReactNode; meta?: ReactNode; children?: ReactNode }) {
  return (
    <header className="mb-5">
      <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-gazette">{eyebrow}</p>
      <div className="mt-1.5 flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h1 className="title text-[28px] font-bold leading-tight text-ink md:text-[34px]">{title}</h1>
        {meta && <p className="text-[14px] text-ink-3">{meta}</p>}
      </div>
      {children}
    </header>
  );
}

/** 요약 숫자 한 줄: 라벨(작게) 위에 값(크게). */
export function Stat({ label, value, tone }: { label: string; value: ReactNode; tone?: "due" | "seal" }) {
  const c = tone === "due" ? "text-due-ink" : tone === "seal" ? "text-seal" : "text-ink";
  return (
    <div className="min-w-0">
      <div className="text-[11px] font-medium text-ink-3">{label}</div>
      <div className={`num mt-0.5 text-[20px] font-semibold leading-none ${c}`}>{value}</div>
    </div>
  );
}

/** 켜고 끄는 거르기 버튼. */
export function Toggle({ on, onClick, children }: { on: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={on}
      className={`h-8 rounded-md border px-3 text-[13px] font-medium active:scale-[0.97] ${on ? "border-ink bg-ink text-sheet" : "border-rule-strong bg-sheet text-ink-2 hover:border-ink-4 hover:text-ink"}`}>
      {children}
    </button>
  );
}

/** 둘 중 하나를 고르는 버튼 묶음. */
export function Segmented<T extends string | boolean>({ label, value, options, onChange }: { label: string; value: T; options: readonly (readonly [T, string])[]; onChange: (v: T) => void }) {
  return (
    <div role="group" aria-label={label} className="flex h-8 overflow-hidden rounded-md border border-rule-strong bg-sheet text-[13px] font-medium">
      {options.map(([v, t]) => (
        <button key={t} type="button" onClick={() => onChange(v)} aria-pressed={value === v}
          className={`px-3 ${value === v ? "bg-ink text-sheet" : "text-ink-2 hover:bg-wash hover:text-ink"}`}>{t}</button>
      ))}
    </div>
  );
}

/** 시군구 같은 고르기 칩. */
export function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={on}
      className={`h-7 rounded-full border px-2.5 text-[12.5px] ${on ? "border-gazette bg-gazette text-sheet" : "border-rule bg-sheet text-ink-2 hover:border-rule-strong hover:text-ink"}`}>
      {children}
    </button>
  );
}

/** 3기 신도시 표지. */
export function NewTownMark() {
  return <span className="ml-1.5 inline-block rounded-[3px] border border-gazette/40 px-1 py-px align-[1px] text-[10px] font-semibold leading-tight text-gazette">3기 신도시</span>;
}

/** 표 위 거르기 줄 컨테이너. */
export function Toolbar({ children }: { children: ReactNode }) {
  return <div className="flex flex-wrap items-center gap-2 rounded-lg border border-rule bg-sheet px-3 py-2.5">{children}</div>;
}

export function FilterInput({ id, value, onChange, placeholder }: { id: string; value: string; onChange: (v: string) => void; placeholder: string }) {
  return (
    <>
      <label className="sr-only" htmlFor={id}>{placeholder}</label>
      <input id={id} value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder}
        className="field h-8 w-56 rounded-md border px-2.5 text-[13px] text-ink placeholder:text-ink-4 focus:border-gazette focus:outline-none focus:ring-2 focus:ring-gazette/20" />
    </>
  );
}
