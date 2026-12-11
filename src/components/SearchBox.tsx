import { useId, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { Search } from "lucide-react";
import { search, useIndex } from "../lib/history";

/** 지구명·블록·고시번호로 지구를 찾아 바로 이동한다. 위·아래 화살표와 Enter로 고른다. */
export default function SearchBox({ autoFocus = false, big = false, soft = false }: { autoFocus?: boolean; big?: boolean; soft?: boolean }) {
  const { data } = useIndex();
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [cur, setCur] = useState(0);
  const nav = useNavigate();
  const id = useId();
  const box = useRef<HTMLInputElement>(null);
  const hits = useMemo(() => (data ? search(data, q) : []), [data, q]);
  const go = (name: string) => {
    setOpen(false);
    setQ("");
    box.current?.blur();
    nav(`/d/${encodeURIComponent(name)}`);
  };
  return (
    <div className={`relative w-full ${big || soft ? "" : "max-w-md"}`}>
      <label htmlFor={id} className="sr-only">지구 찾기</label>
      <Search aria-hidden className={`pointer-events-none absolute top-1/2 -translate-y-1/2 text-ink-3 ${big ? "left-5 size-5" : soft ? "left-3.5 size-4" : "left-2.5 size-3.5"}`} />
      <input
        ref={box}
        id={id}
        autoFocus={autoFocus}
        value={q}
        onChange={(e) => { setQ(e.target.value); setOpen(true); setCur(0); }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 120)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setCur((c) => Math.min(c + 1, hits.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setCur((c) => Math.max(c - 1, 0)); }
          else if (e.key === "Enter" && hits[cur]) go(hits[cur].d.name);
          else if (e.key === "Escape") setOpen(false);
        }}
        role="combobox"
        aria-expanded={open && hits.length > 0}
        aria-controls={`${id}-list`}
        aria-activedescendant={hits[cur] ? `${id}-${cur}` : undefined}
        placeholder={big ? "지구명, 블록, 고시번호를 입력하세요" : soft ? "지구명, 블록, 고시번호 검색" : "지구·블록·고시번호 찾기"}
        className={big
          ? "field h-14 w-full rounded-lg border-2 border-gazette! pl-13 pr-28 text-[17px] text-ink placeholder:text-ink-4 focus:outline-none focus:ring-4 focus:ring-gazette/15"
          : soft ? "field h-10 w-full rounded-xl border-transparent! bg-wash! pl-10 pr-3 text-[15px] text-ink placeholder:text-ink-3 focus:bg-sheet! focus:outline-none focus:ring-2 focus:ring-gazette/40"
          : "field h-8 w-full rounded-md border pl-8 pr-3 text-[12.5px] text-ink placeholder:text-ink-4 focus:border-gazette focus:outline-none focus:ring-2 focus:ring-gazette/20"}
      />
      {big && (
        <button type="button" onClick={() => hits[cur] && go(hits[cur].d.name)}
          className="absolute right-2 top-1/2 h-10 -translate-y-1/2 rounded-md bg-gazette px-5 text-[16px] font-semibold text-sheet hover:bg-gazette-deep focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-gazette/30">검색</button>
      )}
      {open && q.trim() && (
        <ul id={`${id}-list`} role="listbox" className={`absolute left-0 right-0 z-40 max-h-96 overflow-y-auto rounded-md border border-rule-strong bg-sheet py-1 shadow-[0_8px_24px_rgb(0_0_0/0.08)] ${big ? "top-16 text-[16px]" : "top-10"}`}>
          {hits.length === 0 && <li className="px-3 py-2 text-sm text-ink-3">찾는 지구가 없어요. 지구명 일부나 고시번호(예: 2021-1549)로 찾아 보세요.</li>}
          {hits.map((h, i) => (
            <li
              key={h.d.name}
              id={`${id}-${i}`}
              role="option"
              aria-selected={i === cur}
              onMouseDown={(e) => { e.preventDefault(); go(h.d.name); }}
              onMouseEnter={() => setCur(i)}
              className={`flex cursor-pointer items-baseline gap-2 px-3 py-2 text-sm ${i === cur ? "bg-gazette-wash" : ""}`}
            >
              <span className="font-semibold text-ink">{h.d.name}</span>
              <span className="text-xs text-ink-3">{h.d.sido}{h.d.sigungu ? ` ${h.d.sigungu}` : ""}</span>
              {h.why !== "지구명" && <span className="ml-auto truncate text-xs text-gazette">{h.why}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
