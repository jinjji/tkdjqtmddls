import type { ReactNode } from "react";
import { Link } from "react-router";
import ChatWidget from "./ChatWidget";
import SearchBox from "./SearchBox";

/** 메인 화면의 틀(토스증권형): 흰 머리말(로고·검색·메뉴), 연회색 바탕, 흰 둥근 카드. 왼쪽 탭은 두지 않는다. */
export default function PublicShell({ children, footer }: { children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="look-toss min-h-screen bg-paper text-ink" style={{ wordBreak: "keep-all" }}>
      <header className="sticky top-0 z-30 bg-sheet/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1280px] flex-wrap items-center gap-x-6 gap-y-2 px-5 py-3 md:h-16 md:flex-nowrap md:py-0">
          <Link to="/" className="flex items-center gap-2 whitespace-nowrap text-[17px] font-bold tracking-[-0.02em] text-ink">
            <span aria-hidden className="grid size-7 place-items-center rounded-lg bg-gazette text-[13px] font-bold text-sheet">승</span>
            공공주택 승인 이력
          </Link>
          <nav aria-label="주 메뉴" className="order-2 ml-auto md:order-3 md:ml-0">
            <ul className="flex items-center gap-1 whitespace-nowrap text-[15px] font-semibold text-ink-2">
              <li><Link to="/g/3기신도시" className="rounded-lg px-3 py-2 hover:bg-wash hover:text-ink">3기 신도시</Link></li>
              <li className="hidden sm:block"><Link to="/r/경기" className="rounded-lg px-3 py-2 hover:bg-wash hover:text-ink">지역별 표</Link></li>
            </ul>
          </nav>
          <div className="order-3 w-full md:order-2 md:ml-auto md:w-[360px]"><SearchBox soft /></div>
        </div>
      </header>
      <main className="mx-auto max-w-[1280px] px-4 pb-16 pt-6 md:px-5 md:pt-8">{children}</main>
      <footer className="mx-auto max-w-[1280px] px-5 pb-24 text-[13px] leading-relaxed text-ink-3">{footer}</footer>
      <ChatWidget />
    </div>
  );
}
