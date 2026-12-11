import type { ReactNode } from "react";
import { Link } from "react-router";
import SiteHeader from "./SiteHeader";
import ChatWidget from "./ChatWidget";
import { NEW_TOWN, NEW_TOWN_KEY, SIDO_GROUPS, regionTitle, useIndex } from "../lib/history";

/** 왼쪽 탭: 전국(메인), 3기 신도시, 시도(묶음 순). 데스크톱은 세로 고정, 모바일은 위쪽 가로 스크롤. */
type Tab = { key: string | null; to: string; label: string; n?: number; title: string };
function TabLink({ t, on }: { t: Tab; on: boolean }) {
  return (
    <Link to={t.to} aria-current={on ? "page" : undefined} title={t.title}
      className={`flex h-8 items-center gap-2 whitespace-nowrap rounded-md px-2.5 text-[13px] transition-colors duration-100 md:h-7 ${on ? "bg-nav-active font-medium text-nav-active-ink" : "text-nav-ink hover:bg-nav-hover hover:text-ink"}`}>
      {t.label}
      {t.n != null && <span className="num ml-auto text-[11px] text-nav-muted">{t.n}</span>}
    </Link>
  );
}

const Label = ({ children }: { children: string }) => <li className="hidden px-2.5 pb-1 pt-4 text-[11px] font-medium text-nav-muted first:pt-0 md:block">{children}</li>;

export function SideTabs({ active, top = "md:top-12 md:h-[calc(100vh-3rem)]" }: { active: string | null; top?: string }) {
  const { data } = useIndex();
  const count = (g: string[]) => data ? g.reduce((n, s) => n + (data.sido.find((x) => x.sido === s)?.districts ?? 0), 0) : undefined;
  const tab = (g: string[]): Tab => ({ key: g.join(""), to: `/r/${g.join("")}`, label: g.join("·"), n: count(g), title: regionTitle(g.join("")) });
  return (
    <nav aria-label="지역 탭" className={`border-b border-rule bg-nav md:sticky ${top} md:w-[200px] md:shrink-0 md:overflow-y-auto md:border-b-0 md:border-r`}>
      <ul className="flex items-center gap-0.5 overflow-x-auto px-3 py-2 md:flex-col md:items-stretch md:overflow-visible md:px-3 md:py-4">
        <Label>보기</Label>
        <li><TabLink t={{ key: null, to: "/", label: "전국", n: data?.totals.districts, title: "전국 첫 화면" }} on={active === null} /></li>
        <li><TabLink t={{ key: NEW_TOWN_KEY, to: "/g/3기신도시", label: "3기 신도시", n: NEW_TOWN.length, title: "3기 신도시 지구만 모아 보기" }} on={active === NEW_TOWN_KEY} /></li>
        <Label>시도</Label>
        {SIDO_GROUPS.map((g) => <li key={g.join()}><TabLink t={tab(g)} on={active === g.join("")} /></li>)}
      </ul>
    </nav>
  );
}

/** 세부 화면의 틀: 위 머리말, 왼쪽 탭, 본문, 상담 버튼. */
export default function Shell({ active, trail, children }: { active: string | null; trail?: { to?: string; label: string }[]; children: ReactNode }) {
  return (
    <div className="min-h-screen bg-sheet text-ink" style={{ wordBreak: "keep-all" }}>
      <SiteHeader trail={trail} />
      <div className="md:flex">
        <SideTabs active={active} />
        <main className="min-w-0 flex-1 px-4 pb-16 pt-6 md:px-8 md:pt-8">{children}</main>
      </div>
      <ChatWidget />
    </div>
  );
}
