import { useState } from "react";
import { Link } from "react-router";
import SiteHeader from "../components/SiteHeader";
import KoreaMap, { LEGEND } from "../components/KoreaMap";
import ChatWidget from "../components/ChatWidget";
import { SIDO_NAME, fmt, ym, useIndex } from "../lib/history";
import map from "../data/sido-paths.json";

export default function Home() {
  const { data, error } = useIndex();
  const [hover, setHover] = useState<string | null>(null);
  const ranked = data ? [...data.sido].sort((a, b) => b.districts - a.districts) : [];
  const max = Math.max(1, ...ranked.map((s) => s.districts));
  const cur = data && hover ? data.sido.find((s) => s.sido === hover) : null;
  return (
    <div className="min-h-screen bg-[#f3f5f7] text-[#18222f]" style={{ wordBreak: "keep-all" }}>
      <SiteHeader />
      <main className="mx-auto max-w-[1440px] px-4 pb-16 pt-6 md:px-8">
        <h1 className="text-[26px] font-bold leading-tight tracking-[-0.025em] md:text-[32px]">
          {data ? `전국 ${fmt(data.totals.districts)}개 지구의 사업계획 승인 이력` : "사업계획 승인 이력"}
        </h1>
        <p className="mt-2 max-w-[68ch] text-[15px] leading-relaxed text-[#4a5563]">
          국토교통부 공공주택 건설사업계획 승인 고시를 지구와 블록별로 이었어요.
          {data && <> 2017년 1월부터 {ym(data.asOf)}까지 게재된 고시 {fmt(data.totals.notices)}건, 사업 {fmt(data.totals.projects)}개를 담았어요. 지도에서 시도를 누르거나 위 검색창에 지구명을 넣어 보세요.</>}
        </p>
        {error && <p role="alert" className="mt-6 rounded-md border border-[#b42318]/30 bg-white p-4 text-[#b42318]">{error}</p>}
        {data && (
          <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
            <section aria-labelledby="map-h" className="order-2 rounded-lg border border-[#d7dde5] bg-white p-4 lg:order-1">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 id="map-h" className="text-[15px] font-semibold">시도별 지구 수</h2>
                <ul className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-[#4a5563]" aria-label="색 범례">
                  {LEGEND.map(([t, c]) => <li key={t} className="flex items-center gap-1"><span className="inline-block size-3 rounded-sm" style={{ background: c }} />{t}</li>)}
                </ul>
              </div>
              <div className="mx-auto mt-2 max-w-[620px]"><KoreaMap sido={data.sido} hover={hover} onHover={setHover} /></div>
              <p className="min-h-6 text-center text-sm text-[#4a5563]" aria-live="polite">
                {cur ? <><b className="text-[#18222f]">{SIDO_NAME[cur.sido]}</b> 지구 {fmt(cur.districts)}개, 사업 {fmt(cur.projects)}개, 고시 {fmt(cur.notices)}건</> : "시도를 누르면 그 지역의 지구 목록으로 가요."}
              </p>
            </section>
            <section aria-labelledby="list-h" className="order-1 rounded-lg border border-[#d7dde5] bg-white lg:order-2">
              <h2 id="list-h" className="border-b border-[#e4e8ee] px-4 py-3 text-[15px] font-semibold">시도 목록</h2>
              <table className="w-full text-sm">
                <thead className="text-left text-xs text-[#5b6675]">
                  <tr><th className="px-4 py-2 font-medium">시도</th><th className="px-2 py-2 font-medium">지구</th><th className="hidden px-2 py-2 text-right font-medium sm:table-cell">사업</th><th className="px-4 py-2 text-right font-medium">고시</th></tr>
                </thead>
                <tbody>
                  {ranked.map((s) => (
                    <tr key={s.sido} onMouseEnter={() => setHover(s.sido)} onMouseLeave={() => setHover(null)} className={`border-t border-[#eef1f5] ${hover === s.sido ? "bg-[#eaf1f9]" : ""}`}>
                      <td className="px-4 py-2"><Link to={`/r/${s.sido}`} className="font-semibold text-[#18222f] hover:text-[#1f5fa8] hover:underline">{SIDO_NAME[s.sido]}</Link></td>
                      <td className="w-[45%] px-2 py-2">
                        <div className="flex items-center gap-2">
                          <span className="w-8 text-right tabular-nums">{s.districts}</span>
                          <span aria-hidden className="h-2 rounded-sm bg-[#2f6aa3]" style={{ width: `${(s.districts / max) * 100}%` }} />
                        </div>
                      </td>
                      <td className="hidden px-2 py-2 text-right tabular-nums text-[#4a5563] sm:table-cell">{fmt(s.projects)}</td>
                      <td className="px-4 py-2 text-right tabular-nums text-[#4a5563]">{fmt(s.notices)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </div>
        )}
        <p className="mt-8 text-xs leading-relaxed text-[#5b6675]">
          자료: 대한민국 전자관보 국토교통부 고시(공공주택 건설사업계획 승인·변경·취소). 2017년 이전 고시는 선행 승인을 잇는 데 필요한 것만 넣었어요. 지도 경계: {map.source}.
        </p>
      </main>
      <ChatWidget />
    </div>
  );
}
