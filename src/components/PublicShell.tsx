import type { ReactNode } from "react";
import { Link } from "react-router";
import ChatWidget from "./ChatWidget";
import SearchBox from "./SearchBox";
import { SideTabs } from "./Shell";

/** 메인 화면의 틀(토스증권형): 흰 머리말(로고·검색·메뉴), 왼쪽 지역 탭, 연회색 바탕 위 흰 둥근 카드. */
export default function PublicShell({ children, footer }: { children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="look-toss min-h-screen bg-paper text-ink" style={{ wordBreak: "keep-all" }}>
      <header className="sticky top-0 z-30 border-b border-rule bg-sheet/95 backdrop-blur">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2 px-5 py-3 md:h-14 md:flex-nowrap md:py-0">
          <Link to="/" className="flex items-center gap-2 whitespace-nowrap text-[15px] font-bold tracking-[-0.02em] text-ink">
            <span aria-hidden className="grid size-6 place-items-center rounded-md bg-gazette text-[11.5px] font-bold text-sheet">승</span>
            공공주택 승인 이력
          </Link>
          <nav aria-label="주 메뉴" className="order-2 ml-auto md:order-3 md:ml-0">
            <ul className="flex items-center gap-1 whitespace-nowrap text-[13px] font-semibold text-ink-2">
              <li><Link to="/g/3기신도시" className="rounded-lg px-3 py-2 hover:bg-wash hover:text-ink">3기 신도시</Link></li>
              <li className="hidden sm:block"><Link to="/r/경기" className="rounded-lg px-3 py-2 hover:bg-wash hover:text-ink">지역별 표</Link></li>
            </ul>
          </nav>
          <div className="order-3 w-full md:order-2 md:ml-auto md:w-[320px]"><SearchBox soft /></div>
        </div>
      </header>
      <div className="md:flex">
        <SideTabs active={null} top="md:top-14 md:h-[calc(100vh-3.5rem)]" />
        <div className="min-w-0 flex-1">
          <main className="mx-auto max-w-[1280px] px-4 pb-16 pt-5 md:px-6 md:pt-6">{children}</main>
          <footer className="mx-auto max-w-[1280px] px-5 pb-24 text-[11.5px] leading-relaxed text-ink-3 md:px-7">{footer}</footer>
        </div>
      </div>
      <ChatWidget />
    </div>
  );
}
