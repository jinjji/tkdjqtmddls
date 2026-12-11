import type { ReactNode } from "react";
import { Link } from "react-router";
import ChatWidget from "./ChatWidget";

/** 메인 화면의 틀(정부 표준형): 위 머리말, 한 단 본문, 아래 바닥글. 왼쪽 탭은 두지 않는다. */
export default function PublicShell({ children, footer }: { children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="look-public min-h-screen bg-sheet text-ink" style={{ wordBreak: "keep-all" }}>
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-gazette focus:px-4 focus:py-2 focus:text-sheet">본문 바로가기</a>
      <header className="border-b border-rule bg-sheet">
        <div className="mx-auto flex h-16 max-w-[1200px] items-center gap-6 px-5 md:h-[72px]">
          <Link to="/" className="whitespace-nowrap text-[17px] font-bold tracking-[-0.02em] text-ink md:text-[20px]">공공주택 사업승인 이력</Link>
          <nav aria-label="주 메뉴" className="ml-auto">
            <ul className="flex items-center gap-1 whitespace-nowrap text-[15px] font-medium text-ink-2 md:gap-2 md:text-[16px]">
              <li><Link to="/g/3기신도시" className="rounded-md px-2.5 py-2 hover:bg-wash hover:text-gazette md:px-3">3기 신도시</Link></li>
              <li className="hidden sm:block"><a href="#region" className="rounded-md px-2.5 py-2 hover:bg-wash hover:text-gazette md:px-3">지역별 보기</a></li>
              <li className="hidden sm:block"><a href="#ending" className="rounded-md px-2.5 py-2 hover:bg-wash hover:text-gazette md:px-3">종료 예정</a></li>
            </ul>
          </nav>
        </div>
      </header>
      <main id="main">{children}</main>
      <footer className="mt-20 border-t border-rule bg-paper">
        <div className="mx-auto max-w-[1200px] px-5 py-10 text-[14px] leading-relaxed text-ink-3">
          <p className="text-[15px] font-semibold text-ink-2">공공주택 사업승인 이력</p>
          {footer}
        </div>
      </footer>
      <ChatWidget />
    </div>
  );
}
