import { Link } from "react-router";
import SearchBox from "./SearchBox";

/** 모든 화면 위쪽: 제목(전국으로 돌아가기), 경로, 검색창. */
export default function SiteHeader({ trail = [] }: { trail?: { to?: string; label: string }[] }) {
  return (
    <header className="border-b border-[#d7dde5] bg-white">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3 md:px-8">
        <Link to="/" className="text-[17px] font-bold tracking-[-0.02em] text-[#18222f] hover:text-[#1f5fa8]">공공주택 사업승인 이력</Link>
        {trail.length > 0 && (
          <nav aria-label="현재 위치" className="text-sm text-[#5b6675]">
            <ol className="flex flex-wrap items-center gap-1.5">
              <li><Link to="/" className="hover:text-[#1f5fa8] hover:underline">전국</Link></li>
              {trail.map((t) => (
                <li key={t.label} className="flex items-center gap-1.5">
                  <span aria-hidden>/</span>
                  {t.to ? <Link to={t.to} className="hover:text-[#1f5fa8] hover:underline">{t.label}</Link> : <span aria-current="page" className="font-semibold text-[#18222f]">{t.label}</span>}
                </li>
              ))}
            </ol>
          </nav>
        )}
        <div className="ml-auto w-full sm:w-auto sm:min-w-[320px]"><SearchBox /></div>
      </div>
    </header>
  );
}
