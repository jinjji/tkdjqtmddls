import { Link } from "react-router";
import SearchBox from "./SearchBox";

/** 세부 화면 위쪽 48px 줄: 글자 로고, 현재 위치, 검색창. */
export default function SiteHeader({ trail = [] }: { trail?: { to?: string; label: string }[] }) {
  return (
    <header className="sticky top-0 z-30 border-b border-rule bg-sheet/90 backdrop-blur">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-2 md:h-12 md:flex-nowrap md:py-0">
        <Link to="/" className="text-[14px] font-semibold tracking-[-0.01em] text-ink hover:text-ink-2">공공주택 승인 이력</Link>
        <nav aria-label="현재 위치" className="min-w-0 text-[13px] text-ink-3">
          <ol className="flex items-center gap-1.5 truncate">
            <li aria-hidden className="text-rule-strong">/</li>
            <li><Link to="/" className="hover:text-ink">전국</Link></li>
            {trail.map((t) => (
              <li key={t.label} className="flex items-center gap-1.5">
                <span aria-hidden className="text-rule-strong">/</span>
                {t.to ? <Link to={t.to} className="hover:text-ink">{t.label}</Link> : <span aria-current="page" className="font-medium text-ink">{t.label}</span>}
              </li>
            ))}
          </ol>
        </nav>
        <div className="ml-auto w-full md:w-[300px]"><SearchBox /></div>
      </div>
    </header>
  );
}
