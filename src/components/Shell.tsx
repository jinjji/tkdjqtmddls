import type { ReactNode } from "react";
import { Link } from "react-router";
import SiteHeader from "./SiteHeader";
import ChatWidget from "./ChatWidget";
import { SIDO_NAME, SIDO_ORDER, useIndex } from "../lib/history";

/** 왼쪽 탭: 전국(메인)과 17개 시도. 데스크톱은 세로 고정, 모바일은 위쪽 가로 스크롤. */
function SideTabs({ active }: { active: string | null }) {
  const { data } = useIndex();
  const count = (s: string) => data?.sido.find((x) => x.sido === s)?.districts;
  const tabs: { key: string | null; to: string; label: string; n?: number }[] = [
    { key: null, to: "/", label: "전국", n: data?.totals.districts },
    ...SIDO_ORDER.map((s) => ({ key: s, to: `/r/${s}`, label: s, n: count(s) })),
  ];
  return (
    <nav aria-label="지역 탭" className="border-b border-[#d7dde5] bg-white md:sticky md:top-0 md:h-screen md:w-44 md:shrink-0 md:overflow-y-auto md:border-b-0 md:border-r">
      <ul className="flex gap-1 overflow-x-auto px-3 py-2 md:flex-col md:gap-0.5 md:overflow-visible md:px-2 md:py-4">
        {tabs.map((t) => {
          const on = t.key === active;
          return (
            <li key={t.to} className={t.key === null ? "md:mb-2 md:border-b md:border-[#e4e8ee] md:pb-2" : ""}>
              <Link
                to={t.to}
                aria-current={on ? "page" : undefined}
                title={t.key ? SIDO_NAME[t.key] : "전국 지도"}
                className={`flex items-center gap-2 whitespace-nowrap rounded-md px-3 py-1.5 text-sm md:py-2 ${on ? "bg-[#18222f] font-semibold text-white" : "text-[#18222f] hover:bg-[#eef1f5]"}`}
              >
                {t.label}
                {t.n != null && <span className={`ml-auto text-xs tabular-nums ${on ? "text-white/70" : "text-[#8a94a3]"}`}>{t.n}</span>}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/** 모든 화면의 틀: 위 머리말, 왼쪽 탭, 본문, 상담 버튼. */
export default function Shell({ active, trail, children }: { active: string | null; trail?: { to?: string; label: string }[]; children: ReactNode }) {
  return (
    <div className="min-h-screen bg-[#f3f5f7] text-[#18222f]" style={{ wordBreak: "keep-all" }}>
      <SiteHeader trail={trail} />
      <div className="md:flex">
        <SideTabs active={active} />
        <main className="min-w-0 flex-1 px-4 pb-16 pt-6 md:px-6 lg:px-8">{children}</main>
      </div>
      <ChatWidget />
    </div>
  );
}
