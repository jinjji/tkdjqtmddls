import { Link } from "react-router";
import SearchBox from "./SearchBox";

/** 모든 화면 위쪽: 제목(전국으로 돌아가기), 경로, 검색창. */
export default function SiteHeader({ trail = [] }: { trail?: { to?: string; label: string }[] }) {
  return (
    <header className="border-b border-rule bg-sheet">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2.5 px-4 py-2.5 md:px-6">
        <Link to="/" className="group flex items-center gap-2.5 text-ink">
          <span aria-hidden className="grid size-8 place-items-center rounded-[4px] border-[1.5px] border-seal text-[10px] font-bold leading-[1.05] text-seal [writing-mode:horizontal-tb]">승인<br />이력</span>
          <span className="leading-tight">
            <span className="title block text-[16px] font-bold group-hover:text-gazette">공공주택 사업승인 이력</span>
            <span className="block text-[11px] text-ink-3">전자관보 고시로 잇는 블록별 승인 흐름</span>
          </span>
        </Link>
        {trail.length > 0 && (
          <nav aria-label="현재 위치" className="text-[13px] text-ink-3">
            <ol className="flex flex-wrap items-center gap-1.5">
              <li><Link to="/" className="hover:text-gazette hover:underline">전국</Link></li>
              {trail.map((t) => (
                <li key={t.label} className="flex items-center gap-1.5">
                  <span aria-hidden>/</span>
                  {t.to ? <Link to={t.to} className="hover:text-gazette hover:underline">{t.label}</Link> : <span aria-current="page" className="font-semibold text-ink">{t.label}</span>}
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
