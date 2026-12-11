import { useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

/**
 * 마우스를 올리거나(데스크톱) 누르면(휴대폰) 메모 내용을 띄우는 버튼.
 * 표가 스크롤 상자 안에 있어 잘리지 않도록 말풍선은 body에 fixed로 그린다.
 */
export default function Memo({ label, text, tone = "warn" }: { label: ReactNode; text: string; tone?: "warn" | "info" }) {
  const ref = useRef<HTMLButtonElement>(null);
  const [pos, setPos] = useState<{ x: number; y: number; up: boolean } | null>(null);
  const [pinned, setPinned] = useState(false);
  const show = () => {
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    const up = r.bottom + 180 > window.innerHeight;
    setPos({ x: Math.min(Math.max(8, r.left), window.innerWidth - 328), y: up ? r.top - 6 : r.bottom + 6, up });
  };
  const hide = () => { if (!pinned) setPos(null); };
  const color = tone === "warn" ? "text-[#8a560c] decoration-[#d9a54a]" : "text-[#5b6675] decoration-[#b3bbc6]";
  return (
    <>
      <button
        ref={ref}
        type="button"
        onMouseEnter={show}
        onMouseLeave={hide}
        onFocus={show}
        onBlur={() => { setPinned(false); setPos(null); }}
        onClick={() => { if (pinned) { setPinned(false); setPos(null); } else { setPinned(true); show(); } }}
        aria-expanded={!!pos}
        className={`cursor-help text-left text-xs underline decoration-dotted underline-offset-2 ${color}`}
      >
        {label}
      </button>
      {pos && createPortal(
        <div
          role="tooltip"
          style={{ left: pos.x, top: pos.y, transform: pos.up ? "translateY(-100%)" : undefined, wordBreak: "keep-all" }}
          className="pointer-events-none fixed z-[100] w-80 whitespace-pre-line rounded-md border border-[#d7dde5] bg-white px-3 py-2 text-xs leading-relaxed text-[#18222f] shadow-lg"
        >
          {text}
        </div>,
        document.body,
      )}
    </>
  );
}
