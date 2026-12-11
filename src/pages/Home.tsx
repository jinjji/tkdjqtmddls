import { useState } from "react";
import { Link } from "react-router";
import Shell from "../components/Shell";
import KoreaMap, { LEGEND } from "../components/KoreaMap";
import { NewTownMark, PageHead, Stat } from "../components/ui";
import { NEW_TOWN, SIDO_NAME, SIDO_ORDER, addMonths, fmt, thisMonth, useEnding, useIndex, ym, type Ending } from "../lib/history";
import map from "../data/sido-paths.json";

const dot = (s: string) => s.replace("-", ".");

/** 이번 달~6개월 뒤 7칸 달력 띠: 달마다 끝나는 사업 수. 누르면 그 달만 본다. */
function MonthStrip({ months, counts, pick, onPick }: { months: string[]; counts: Record<string, number>; pick: string | null; onPick: (m: string | null) => void }) {
  const max = Math.max(1, ...Object.values(counts));
  return (
    <div role="group" aria-label="종료 달로 거르기" className="grid grid-cols-7 gap-1">
      {months.map((m) => {
        const n = counts[m] ?? 0;
        const on = pick === m;
        return (
          <button key={m} type="button" onClick={() => onPick(on ? null : m)} aria-pressed={on} disabled={!n}
            className={`group flex flex-col items-stretch rounded-md border px-1 pb-1.5 pt-1 text-center disabled:opacity-40 ${on ? "border-due-ink bg-due" : "border-rule-soft hover:border-rule-strong"}`}>
            <span className="flex h-9 items-end justify-center">
              <span className={`w-3 rounded-t-[2px] ${on ? "bg-due-ink" : "bg-due-ink/35 group-hover:bg-due-ink/60"}`} style={{ height: `${Math.max(8, (n / max) * 100)}%` }} />
            </span>
            <span className="num mt-1 text-[13px] font-semibold text-ink">{n}</span>
            <span className="num text-[10.5px] text-ink-3">{m.slice(2).replace("-", ".")}</span>
          </button>
        );
      })}
    </div>
  );
}

/** 시도별로 이번 달~6개월 뒤에 사업기간이 끝나는 유효 블록. 이 화면의 초점. */
function EndingList({ hover, onHover }: { hover: string | null; onHover: (s: string | null) => void }) {
  const { data, error } = useEnding();
  const [pick, setPick] = useState<string | null>(null);
  const from = thisMonth();
  const months = Array.from({ length: 7 }, (_, i) => addMonths(from, i));
  const all = (data?.blocks ?? []).filter((e) => e.end >= from && e.end <= months[6]);
  const counts = all.reduce<Record<string, number>>((m, e) => ({ ...m, [e.end]: (m[e.end] ?? 0) + 1 }), {});
  const list = pick ? all.filter((e) => e.end === pick) : all;
  const bySido = SIDO_ORDER.map((s) => [s, list.filter((e) => e.sido === s)] as [string, Ending[]]).filter(([, es]) => es.length);
  return (
    <section aria-labelledby="end-h" className="flex min-h-0 flex-col overflow-hidden rounded-lg border border-rule bg-sheet">
      <div className="border-b border-rule-soft px-5 pb-4 pt-4">
        <div className="flex items-baseline justify-between gap-3">
          <h2 id="end-h" className="text-[15px] font-semibold text-ink">6개월 안에 사업기간이 끝나는 블록</h2>
          <span className="num text-[12px] text-ink-3">{dot(from)} – {dot(months[6])}</span>
        </div>
        <p className="mt-1 flex items-baseline gap-1.5">
          <span className="num text-[34px] font-semibold leading-none text-due-ink">{data ? all.length : "–"}</span>
          <span className="text-[13px] text-ink-2">건 · 유효 사업, 종료가 빠른 순</span>
        </p>
        <div className="mt-3"><MonthStrip months={months} counts={counts} pick={pick} onPick={setPick} /></div>
      </div>
      {error && <p role="alert" className="p-4 text-sm text-seal">{error}</p>}
      {!data && !error && <p className="p-4 text-sm text-ink-3">불러오는 중이에요…</p>}
      {data && list.length === 0 && <p className="p-5 text-sm text-ink-3">이 기간에 끝나는 사업이 없어요.</p>}
      <div className="min-h-0 flex-1 overflow-y-auto lg:max-h-[560px]">
        {bySido.map(([s, es]) => (
          <div key={s} onMouseEnter={() => onHover(s)} onMouseLeave={() => onHover(null)}>
            <h3 className={`sticky top-0 z-10 flex items-baseline gap-2 border-b border-rule-soft px-5 py-1.5 text-[12.5px] font-semibold ${hover === s ? "bg-gazette-wash" : "bg-sheet-2"}`}>
              <Link to={`/r/${s}`} className="text-ink hover:text-gazette hover:underline">{SIDO_NAME[s]}</Link>
              <span className="num text-[11px] font-normal text-ink-3">{es.length}</span>
            </h3>
            <ul>
              {es.map((e) => (
                <li key={e.district + e.label + e.end} className="grid grid-cols-[3.6rem_minmax(0,1fr)_auto] items-center gap-x-3 border-b border-rule-soft px-5 py-2 last:border-b-0 hover:bg-wash">
                  <span className="num rounded-[3px] bg-due py-0.5 text-center text-[12.5px] font-semibold text-due-ink">{dot(e.end).slice(2)}</span>
                  <span className="min-w-0 truncate text-[13.5px]">
                    <Link to={`/d/${encodeURIComponent(e.district)}`} className="font-semibold text-ink hover:text-gazette hover:underline">{e.district}</Link>
                    {NEW_TOWN.includes(e.district) && <NewTownMark />}
                    <span className="ml-1.5 text-ink-2">{e.block ?? <span className="text-[12px] text-ink-3" title={e.label}>블록 미기재</span>}</span>
                    {e.units != null && <span className="num ml-1.5 text-[11.5px] text-ink-3">{fmt(e.units)}세대</span>}
                  </span>
                  <a href={e.last.url} target="_blank" rel="noreferrer" title={`최근 고시(${e.last.type}) 전자관보 원문 열기`}
                    className="num border-l-2 border-gazette/50 pl-2 text-right text-[11px] leading-snug text-ink-3 hover:border-gazette hover:text-gazette">
                    <span className="block">{e.last.date}</span>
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
  const { data: ending } = useEnding();
  const [hover, setHover] = useState<string | null>(null);
  const cur = data && hover ? data.sido.find((s) => s.sido === hover) : null;
  const from = thisMonth();
  const soon = ending ? ending.blocks.filter((e) => e.end >= from && e.end <= addMonths(from, 6)).length : null;
  return (
    <Shell active={null}>
      <PageHead eyebrow="전국" title="사업계획 승인 이력" meta={data ? `2017.01 – ${ym(data.asOf)} 전자관보 고시 기준` : undefined}>
        <p className="mt-2 max-w-[68ch] text-[14px] leading-relaxed text-ink-2">
          국토교통부 공공주택 건설사업계획 승인·변경·취소 고시를 지구와 블록별로 이었어요. 지역 탭이나 지도에서 시도를 고르면 블록별 승인 흐름 표가 나와요.
        </p>
      </PageHead>
      {error && <p role="alert" className="rounded-md border border-seal/30 bg-sheet p-4 text-seal">{error}</p>}
      {data && (
        <>
          <div className="mb-5 grid grid-cols-2 gap-x-6 gap-y-3 rounded-lg border border-rule bg-sheet px-5 py-3.5 sm:grid-cols-4">
            <Stat label="지구" value={fmt(data.totals.districts)} />
            <Stat label="사업(블록)" value={fmt(data.totals.projects)} />
            <Stat label="고시" value={fmt(data.totals.notices)} />
            <Stat label="6개월 안 종료" value={soon ?? "–"} tone="due" />
          </div>
          <div className="grid gap-5 lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)]">
            <section aria-labelledby="map-h" className="rounded-lg border border-rule bg-sheet px-5 py-4">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 id="map-h" className="text-[15px] font-semibold text-ink">시도별 지구 수</h2>
                <ul className="flex flex-wrap gap-x-2.5 gap-y-1 text-[11px] text-ink-3" aria-label="색 범례">
                  {LEGEND.map(([t, c]) => <li key={t} className="flex items-center gap-1"><span className="inline-block size-2.5 rounded-[2px]" style={{ background: c }} />{t}</li>)}
                </ul>
              </div>
              <div className="mx-auto mt-2 max-w-[520px]"><KoreaMap sido={data.sido} hover={hover} onHover={setHover} /></div>
              <p className="min-h-6 text-center text-[13px] text-ink-2" aria-live="polite">
                {cur ? <><b className="text-ink">{SIDO_NAME[cur.sido]}</b> 지구 <span className="num">{fmt(cur.districts)}</span> · 사업 <span className="num">{fmt(cur.projects)}</span> · 고시 <span className="num">{fmt(cur.notices)}</span></> : "시도를 누르면 그 지역의 승인 흐름 표로 가요."}
              </p>
            </section>
            <EndingList hover={hover} onHover={setHover} />
          </div>
        </>
      )}
      <p className="mt-8 max-w-[90ch] text-[11.5px] leading-relaxed text-ink-3">
        자료: 대한민국 전자관보 국토교통부 고시(공공주택 건설사업계획 승인·변경·취소). 2017년 이전 고시는 선행 승인을 잇는 데 필요한 것만 넣었어요.
        {data && <> 사업기간 종료월은 각 사업의 최근 고시 원문에서 읽은 값이에요(유효 사업 {fmt(data.endCoverage.valid)}개 중 {fmt(data.endCoverage.have)}개 확인).</>} 지도 경계: {map.source}.
      </p>
    </Shell>
  );
}
