import { useState } from "react";
import { Link } from "react-router";
import Shell from "../components/Shell";
import KoreaMap, { LEGEND } from "../components/KoreaMap";
import { NEW_TOWN, SIDO_NAME, SIDO_ORDER, addMonths, fmt, thisMonth, useEnding, useIndex, ym, type Ending } from "../lib/history";
import map from "../data/sido-paths.json";

const dot = (s: string) => s.replace("-", ".");

/** 오른쪽: 시도별로 이번 달~6개월 뒤에 사업기간이 끝나는 유효 블록. */
function EndingList({ hover, onHover }: { hover: string | null; onHover: (s: string | null) => void }) {
  const { data, error } = useEnding();
  const from = thisMonth();
  const to = addMonths(from, 6);
  const list = (data?.blocks ?? []).filter((e) => e.end >= from && e.end <= to);
  const bySido = SIDO_ORDER.map((s) => [s, list.filter((e) => e.sido === s)] as [string, Ending[]]).filter(([, es]) => es.length);
  return (
    <section aria-labelledby="end-h" className="flex min-h-0 flex-col rounded-lg border border-[#d7dde5] bg-white">
      <div className="border-b border-[#e4e8ee] px-4 py-3">
        <h2 id="end-h" className="text-[15px] font-semibold">6개월 안에 사업기간이 끝나는 블록</h2>
        <p className="mt-0.5 text-xs text-[#5b6675]">{dot(from)} ~ {dot(to)} 종료 예정 · 유효 사업 {data ? `${list.length}건` : ""} · 시도별, 종료가 빠른 순</p>
      </div>
      {error && <p role="alert" className="p-4 text-sm text-[#b42318]">{error}</p>}
      {!data && !error && <p className="p-4 text-sm text-[#5b6675]">불러오는 중이에요…</p>}
      {data && list.length === 0 && <p className="p-4 text-sm text-[#5b6675]">이 기간에 끝나는 사업이 없어요.</p>}
      <div className="min-h-0 flex-1 overflow-y-auto lg:max-h-[640px]">
        {bySido.map(([s, es]) => (
          <div key={s} onMouseEnter={() => onHover(s)} onMouseLeave={() => onHover(null)}>
            <h3 className={`sticky top-0 z-10 flex items-baseline gap-2 border-b border-t border-[#e4e8ee] px-4 py-1.5 text-sm font-semibold ${hover === s ? "bg-[#eaf1f9]" : "bg-[#f7f9fb]"}`}>
              <Link to={`/r/${s}`} className="hover:text-[#1f5fa8] hover:underline">{SIDO_NAME[s]}</Link>
              <span className="text-xs font-normal text-[#5b6675]">{es.length}건</span>
            </h3>
            <ul>
              {es.map((e) => (
                <li key={e.district + e.label + e.end} className="grid grid-cols-[4.2rem_minmax(0,1fr)_auto] items-start gap-x-3 border-b border-[#eef1f5] px-4 py-2 text-sm last:border-b-0">
                  <span className="rounded bg-[#fff1d6] px-1.5 py-0.5 text-center font-semibold tabular-nums text-[#8a4b00]">{dot(e.end)}</span>
                  <span className="min-w-0">
                    <Link to={`/d/${encodeURIComponent(e.district)}`} className="font-semibold hover:text-[#1f5fa8] hover:underline">{e.district}</Link>
                    {NEW_TOWN.includes(e.district) && <span className="ml-1 inline-block rounded bg-[#1f5fa8] px-1.5 py-px align-[1px] text-[10px] font-semibold text-white">3기 신도시</span>}
                    <span className="ml-1.5 text-[#4a5563]">{e.block ?? <span className="text-xs" title={e.label}>블록 미기재</span>}</span>
                    {e.units != null && <span className="ml-1.5 text-xs tabular-nums text-[#5b6675]">{fmt(e.units)}세대</span>}
                  </span>
                  <a href={e.last.url} target="_blank" rel="noreferrer" title={`최근 고시(${e.last.type}) 전자관보 원문 열기`} className="text-right text-xs leading-snug text-[#5b6675] hover:text-[#1f5fa8]">
                    <span className="block tabular-nums underline decoration-[#c9d1db] underline-offset-2">{e.last.date}</span>
                    <span className="block">{e.last.no}</span>
                  </a>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}

export default function Home() {
  const { data, error } = useIndex();
  const [hover, setHover] = useState<string | null>(null);
  const cur = data && hover ? data.sido.find((s) => s.sido === hover) : null;
  return (
    <Shell active={null}>
      <h1 className="text-[26px] font-bold leading-tight tracking-[-0.025em] md:text-[32px]">
        {data ? `전국 ${fmt(data.totals.districts)}개 지구의 사업계획 승인 이력` : "사업계획 승인 이력"}
      </h1>
      <p className="mt-2 max-w-[72ch] text-[15px] leading-relaxed text-[#4a5563]">
        국토교통부 공공주택 건설사업계획 승인 고시를 지구와 블록별로 이었어요.
        {data && <> 2017년 1월부터 {ym(data.asOf)}까지 게재된 고시 {fmt(data.totals.notices)}건, 사업 {fmt(data.totals.projects)}개를 담았어요. 지역 탭이나 지도에서 시도를 고르면 블록별 승인 흐름 표가 나와요.</>}
      </p>
      {error && <p role="alert" className="mt-6 rounded-md border border-[#b42318]/30 bg-white p-4 text-[#b42318]">{error}</p>}
      {data && (
        <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
          <section aria-labelledby="map-h" className="rounded-lg border border-[#d7dde5] bg-white p-4">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 id="map-h" className="text-[15px] font-semibold">시도별 지구 수</h2>
              <ul className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-[#4a5563]" aria-label="색 범례">
                {LEGEND.map(([t, c]) => <li key={t} className="flex items-center gap-1"><span className="inline-block size-3 rounded-sm" style={{ background: c }} />{t}</li>)}
              </ul>
            </div>
            <div className="mx-auto mt-2 max-w-[560px]"><KoreaMap sido={data.sido} hover={hover} onHover={setHover} /></div>
            <p className="min-h-6 text-center text-sm text-[#4a5563]" aria-live="polite">
              {cur ? <><b className="text-[#18222f]">{SIDO_NAME[cur.sido]}</b> 지구 {fmt(cur.districts)}개, 사업 {fmt(cur.projects)}개, 고시 {fmt(cur.notices)}건</> : "시도를 누르면 그 지역의 블록별 승인 흐름 표로 가요."}
            </p>
          </section>
          <EndingList hover={hover} onHover={setHover} />
        </div>
      )}
      <p className="mt-8 text-xs leading-relaxed text-[#5b6675]">
        자료: 대한민국 전자관보 국토교통부 고시(공공주택 건설사업계획 승인·변경·취소). 2017년 이전 고시는 선행 승인을 잇는 데 필요한 것만 넣었어요.
        {data && <> 사업기간 종료월은 각 사업의 최근 고시 원문에서 읽은 값이에요(유효 사업 {fmt(data.endCoverage.valid)}개 중 {fmt(data.endCoverage.have)}개 확인).</>} 지도 경계: {map.source}.
      </p>
    </Shell>
  );
}
