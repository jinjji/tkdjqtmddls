import { useId, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { Search } from "lucide-react";
import { search, useIndex } from "../lib/history";

/** 지구명·블록·고시번호로 지구를 찾아 바로 이동한다. 위·아래 화살표와 Enter로 고른다. */
export default function SearchBox({ autoFocus = false }: { autoFocus?: boolean }) {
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
    <div className="relative w-full max-w-md">
      <label htmlFor={id} className="sr-only">지구 찾기</label>
      <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-[#5b6675]" />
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
        placeholder="지구명, 블록, 고시번호로 찾기"
        className="h-10 w-full rounded-md border border-[#c9d1db] bg-white pl-9 pr-3 text-sm text-[#18222f] placeholder:text-[#7a8594] focus:border-[#1f5fa8] focus:outline-none focus:ring-2 focus:ring-[#1f5fa8]/25"
      />
      {open && q.trim() && (
        <ul id={`${id}-list`} role="listbox" className="absolute left-0 right-0 top-11 z-30 max-h-96 overflow-y-auto rounded-md border border-[#c9d1db] bg-white py-1 shadow-lg">
          {hits.length === 0 && <li className="px-3 py-2 text-sm text-[#5b6675]">찾는 지구가 없어요. 지구명 일부나 고시번호(예: 2021-1549)로 찾아 보세요.</li>}
          {hits.map((h, i) => (
            <li
              key={h.d.name}
              id={`${id}-${i}`}
              role="option"
              aria-selected={i === cur}
              onMouseDown={(e) => { e.preventDefault(); go(h.d.name); }}
              onMouseEnter={() => setCur(i)}
              className={`flex cursor-pointer items-baseline gap-2 px-3 py-2 text-sm ${i === cur ? "bg-[#eaf1f9]" : ""}`}
            >
              <span className="font-semibold text-[#18222f]">{h.d.name}</span>
              <span className="text-xs text-[#5b6675]">{h.d.sido}{h.d.sigungu ? ` ${h.d.sigungu}` : ""}</span>
              {h.why !== "지구명" && <span className="ml-auto truncate text-xs text-[#1f5fa8]">{h.why}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
