import type { ReactNode } from "react";
import { Link } from "react-router";
import SiteHeader from "./SiteHeader";
import ChatWidget from "./ChatWidget";
import { NEW_TOWN, NEW_TOWN_KEY, SIDO_GROUPS, SIDO_NAME, useIndex } from "../lib/history";

/** 왼쪽 탭: 전국(메인), 3기 신도시, 시도(묶음 순). 데스크톱은 세로 고정, 모바일은 위쪽 가로 스크롤. */
type Tab = { key: string | null; to: string; label: string; n?: number; title: string };
function TabLink({ t, on, special }: { t: Tab; on: boolean; special?: boolean }) {
  const look = on
    ? "bg-nav-active text-nav-active-ink font-semibold"
    : special ? "text-gazette font-semibold hover:bg-nav-hover" : "text-nav-ink hover:bg-nav-hover";
  return (
    <Link to={t.to} aria-current={on ? "page" : undefined} title={t.title}
      className={`flex h-8 items-center gap-2 whitespace-nowrap rounded-md px-2.5 text-[13.5px] md:h-[30px] ${look}`}>
      {special && <span aria-hidden className={`size-1.5 rounded-full ${on ? "bg-nav-active-ink" : "bg-gazette"}`} />}
      {t.label}
      {t.n != null && <span className={`num ml-auto text-[11px] ${on ? "opacity-70" : "text-nav-muted"}`}>{t.n}</span>}
    </Link>
  );
}

function SideTabs({ active }: { active: string | null }) {
  const { data } = useIndex();
  const count = (s: string) => data?.sido.find((x) => x.sido === s)?.districts;
  const tab = (s: string): Tab => ({ key: s, to: `/r/${s}`, label: s, n: count(s), title: SIDO_NAME[s] });
  return (
    <nav aria-label="지역 탭" className="border-b border-rule bg-nav md:sticky md:top-0 md:h-screen md:w-[164px] md:shrink-0 md:overflow-y-auto md:border-b-0 md:border-r">
      <ul className="flex items-center gap-1 overflow-x-auto px-3 py-2 md:flex-col md:items-stretch md:gap-0 md:overflow-visible md:px-2.5 md:py-4">
        <li className="hidden px-2.5 pb-1.5 text-[10.5px] font-semibold uppercase tracking-[0.14em] text-nav-muted md:block">보기</li>
        <li><TabLink t={{ key: null, to: "/", label: "전국", n: data?.totals.districts, title: "전국 지도" }} on={active === null} /></li>
        <li className="md:mt-0.5"><TabLink t={{ key: NEW_TOWN_KEY, to: "/g/3기신도시", label: "3기 신도시", n: NEW_TOWN.length, title: "3기 신도시 지구만 모아 보기" }} on={active === NEW_TOWN_KEY} special /></li>
        <li className="hidden px-2.5 pb-1.5 pt-5 text-[10.5px] font-semibold uppercase tracking-[0.14em] text-nav-muted md:block">시도</li>
        {SIDO_GROUPS.map((g) => (
          <li key={g.join()} className={g.length > 1 ? "md:my-1 md:rounded-lg md:bg-nav-pair md:py-0.5" : ""} title={g.length > 1 ? g.map((s) => SIDO_NAME[s]).join("·") : undefined}>
            <ul className="flex gap-1 md:flex-col md:gap-0">
              {g.map((s) => <li key={s}><TabLink t={tab(s)} on={active === s} /></li>)}
            </ul>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/** 모든 화면의 틀: 위 머리말, 왼쪽 탭, 본문, 상담 버튼. */
export default function Shell({ active, trail, children }: { active: string | null; trail?: { to?: string; label: string }[]; children: ReactNode }) {
  return (
    <div className="min-h-screen bg-paper text-ink" style={{ wordBreak: "keep-all" }}>
      <SiteHeader trail={trail} />
      <div className="md:flex">
        <SideTabs active={active} />
        <main className="min-w-0 flex-1 px-4 pb-16 pt-7 md:px-7 lg:px-9">{children}</main>
      </div>
      <ChatWidget />
    </div>
  );
}
