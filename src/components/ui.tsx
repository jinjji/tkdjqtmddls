import type { ReactNode } from "react";

/** 화면 머리: 제목(초점) 옆에 요약 숫자 한 줄, 아래에 설명. */
export function PageHead({ title, meta, children }: { title: ReactNode; meta?: ReactNode; children?: ReactNode }) {
  return (
    <header className="mb-6">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h1 className="text-[22px] font-semibold leading-tight tracking-[-0.02em] text-ink md:text-[24px] [text-wrap:balance]">{title}</h1>
        {meta && <p className="text-[12.5px] text-ink-3">{meta}</p>}
      </div>
      {children}
    </header>
  );
}

/** 요약 숫자: 라벨(작게) 위에 값. 구분선으로 나눈 줄 안에서 쓴다. */
export function Stat({ label, value, tone }: { label: string; value: ReactNode; tone?: "due" | "seal" }) {
  const c = tone === "due" ? "text-due-ink" : tone === "seal" ? "text-seal" : "text-ink";
  return (
    <div className="min-w-0 px-4 py-3 first:pl-0 sm:border-l sm:border-rule sm:first:border-l-0">
      <div className="text-[12px] text-ink-3">{label}</div>
      <div className={`num mt-1 text-[18px] font-medium leading-none ${c}`}>{value}</div>
    </div>
  );
}

/** 요약 숫자 줄: 위아래 선만 있는 띠. */
export function StatRow({ children }: { children: ReactNode }) {
  return <div className="mb-6 grid grid-cols-2 border-y border-rule sm:flex sm:[&>*]:flex-1">{children}</div>;
}

const ctl = "h-7 rounded-md border px-2.5 text-[12.5px] font-medium transition-colors duration-100 active:scale-[0.97] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gazette/30";

/** 켜고 끄는 거르기 버튼. 켜지면 진한 회색 바탕. */
export function Toggle({ on, onClick, children }: { on: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={on}
      className={`${ctl} ${on ? "border-ink bg-ink text-sheet" : "border-rule-strong bg-sheet text-ink-2 hover:bg-wash hover:text-ink"}`}>
      {children}
    </button>
  );
}

/** 둘 중 하나를 고르는 버튼 묶음. */
export function Segmented<T extends string | boolean>({ label, value, options, onChange }: { label: string; value: T; options: readonly (readonly [T, string])[]; onChange: (v: T) => void }) {
  return (
    <div role="group" aria-label={label} className="flex h-7 rounded-md bg-wash p-0.5 text-[12.5px] font-medium">
      {options.map(([v, t]) => (
        <button key={t} type="button" onClick={() => onChange(v)} aria-pressed={value === v}
          className={`rounded-[5px] px-2.5 transition-colors duration-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gazette/30 ${value === v ? "bg-sheet text-ink shadow-[0_0_0_1px_var(--color-rule-strong)]" : "text-ink-3 hover:text-ink"}`}>{t}</button>
      ))}
    </div>
  );
}

/** 시군구 같은 고르기 칩. */
export function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={on}
      className={`h-6 rounded-[4px] px-2 text-[12px] transition-colors duration-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gazette/30 ${on ? "bg-ink text-sheet" : "text-ink-2 hover:bg-wash hover:text-ink"}`}>
      {children}
    </button>
  );
}

/** 3기 신도시 표지: 작은 회색 태그. */
export function NewTownMark() {
  return <span title="3기 신도시" className="ml-1.5 inline-block rounded-[4px] bg-gazette-wash px-1 align-[1px] text-[10.5px] font-medium leading-[16px] text-gazette">3기</span>;
}

/** 표 바로 위 거르기 줄(상자 없이 한 줄). */
export function Toolbar({ children }: { children: ReactNode }) {
  return <div className="flex flex-wrap items-center gap-2">{children}</div>;
}

export function FilterInput({ id, value, onChange, placeholder }: { id: string; value: string; onChange: (v: string) => void; placeholder: string }) {
  return (
    <>
      <label className="sr-only" htmlFor={id}>{placeholder}</label>
      <input id={id} value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder}
        className="field h-7 w-52 rounded-md border px-2.5 text-[12.5px] text-ink placeholder:text-ink-4 focus:border-gazette focus:outline-none focus:ring-2 focus:ring-gazette/20" />
    </>
  );
}
