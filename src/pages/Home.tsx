import { useState } from "react";
import { Link } from "react-router";
import PublicShell from "../components/PublicShell";
import SearchBox from "../components/SearchBox";
import KoreaMap, { LEGEND } from "../components/KoreaMap";
import { NEW_TOWN, SIDO_NAME, SIDO_ORDER, addMonths, fmt, search, thisMonth, useEnding, useIndex, ym, type Index } from "../lib/history";
import map from "../data/sido-paths.json";

const dot = (s: string) => s.replace("-", ".");
const EXAMPLES = ["고양창릉", "2021-1549", "하남교산"];

/** 핵심 숫자 카드. */
function Figure({ label, value, unit, note, tone }: { label: string; value: string; unit: string; note: string; tone?: "due" }) {
  return (
    <div className={`rounded-lg border px-4 py-4 sm:px-6 sm:py-5 ${tone ? "border-due-ink/30 bg-due" : "border-rule bg-sheet"}`}>
      <p className={`text-[15px] font-semibold ${tone ? "text-due-ink" : "text-ink-2"}`}>{label}</p>
      <p className="mt-2 flex items-baseline gap-1">
        <span className={`num text-[26px] sm:text-[34px] font-bold leading-none tracking-[-0.02em] ${tone ? "text-due-ink" : "text-ink"}`}>{value}</span>
        <span className={`text-[16px] font-medium ${tone ? "text-due-ink" : "text-ink-2"}`}>{unit}</span>
      </p>
      <p className="mt-2 text-[13px] text-ink-3 sm:text-[14px]">{note}</p>
    </div>
  );
}

/** 지역에서 찾기: 3기 신도시 바로가기 + 시도 버튼 격자 + 지도. */
function Regions({ data }: { data: Index }) {
  const [hover, setHover] = useState<string | null>(null);
  const count = (s: string) => data.sido.find((x) => x.sido === s)?.districts ?? 0;
  return (
    <section id="region" aria-labelledby="region-h" className="scroll-mt-6">
      <h2 id="region-h" className="text-[26px] font-bold tracking-[-0.02em] text-ink">지역에서 찾기</h2>
      <p className="mt-2 text-[16px] text-ink-2">시도를 고르면 그 지역 모든 지구의 블록별 승인 흐름 표로 이동해요.</p>
      <div className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1fr)_400px]">
        <div>
          <Link to="/g/3기신도시"
            className="flex items-center justify-between rounded-lg border-2 border-gazette bg-gazette-wash px-5 py-4 hover:bg-sheet focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-gazette/25">
            <span>
              <span className="block text-[18px] font-bold text-gazette">3기 신도시 모아 보기</span>
              <span className="mt-0.5 block text-[14px] text-ink-2">{NEW_TOWN.filter((n) => n !== "남양주왕숙2").join(" · ")}</span>
            </span>
            <span aria-hidden className="text-[22px] text-gazette">→</span>
          </Link>
          <ul className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4">
            {SIDO_ORDER.map((s) => (
              <li key={s}>
                <Link to={`/r/${s}`} onMouseEnter={() => setHover(s)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(s)} onBlur={() => setHover(null)}
                  className={`flex h-14 items-center justify-between rounded-lg border px-4 text-[16px] font-semibold focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-gazette/25 ${hover === s ? "border-gazette text-gazette" : "border-rule text-ink"}`}>
                  {s}
                  <span className="num text-[14px] font-normal text-ink-3">지구 {count(s)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
        <div className="rounded-lg border border-rule bg-sheet px-4 pb-3 pt-4">
          <div className="mx-auto max-w-[360px]"><KoreaMap sido={data.sido} hover={hover} onHover={setHover} /></div>
          <ul className="mt-1 flex flex-wrap justify-center gap-x-3 gap-y-1 text-[13px] text-ink-3" aria-label="지도 색 범례(시도별 지구 수)">
            {LEGEND.map(([t, c]) => <li key={t} className="flex items-center gap-1.5"><span className="inline-block size-3 rounded-[2px]" style={{ background: c }} />{t}</li>)}
          </ul>
        </div>
      </div>
    </section>
  );
}

/** 6개월 안에 사업기간이 끝나는 사업: 달 탭 + 시도 선택 + 표. */
function EndingTable() {
  const { data, error } = useEnding();
  const [month, setMonth] = useState<string | null>(null);
  const [sido, setSido] = useState("");
  const [more, setMore] = useState(false);
  const from = thisMonth();
  const months = Array.from({ length: 7 }, (_, i) => addMonths(from, i));
  const inRange = (data?.blocks ?? []).filter((e) => e.end >= from && e.end <= months[6]);
  const bySido = sido ? inRange.filter((e) => e.sido === sido) : inRange;
  const list = month ? bySido.filter((e) => e.end === month) : bySido;
  const shown = more ? list : list.slice(0, 15);
  const sidos = SIDO_ORDER.filter((s) => inRange.some((e) => e.sido === s));
  const tab = (on: boolean) => `-mb-px shrink-0 border-b-[3px] px-4 pb-3 pt-2 text-[16px] focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-gazette/25 ${on ? "border-gazette font-bold text-gazette" : "border-transparent font-medium text-ink-2 hover:text-ink"}`;

  return (
    <section id="ending" aria-labelledby="ending-h" className="scroll-mt-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 id="ending-h" className="text-[26px] font-bold tracking-[-0.02em] text-ink">6개월 안에 사업기간이 끝나는 사업</h2>
          <p className="mt-2 text-[16px] text-ink-2">{dot(from)}부터 {dot(months[6])}까지 사업기간이 끝나는 유효 사업이에요. 종료가 빠른 순으로 보여요.</p>
        </div>
        <label className="flex items-center gap-2 text-[15px] text-ink-2">
          시도
          <select value={sido} onChange={(e) => { setSido(e.target.value); setMore(false); }}
            className="field h-11 rounded-md border px-3 pr-8 text-[15px] text-ink focus:border-gazette focus:outline-none focus:ring-4 focus:ring-gazette/15">
            <option value="">전체</option>
            {sidos.map((s) => <option key={s} value={s}>{SIDO_NAME[s]}</option>)}
          </select>
        </label>
      </div>

      <div role="tablist" aria-label="종료 달" className="mt-6 flex overflow-x-auto overflow-y-hidden border-b border-rule">
        <button type="button" role="tab" aria-selected={month === null} onClick={() => { setMonth(null); setMore(false); }} className={tab(month === null)}>
          전체 <span className="num">{bySido.length}</span>
        </button>
        {months.map((m) => {
          const n = bySido.filter((e) => e.end === m).length;
          return (
            <button key={m} type="button" role="tab" aria-selected={month === m} disabled={!n} onClick={() => { setMonth(m); setMore(false); }} className={`${tab(month === m)} disabled:text-ink-4`}>
              <span className="num">{dot(m)}</span> <span className="num text-[14px] font-normal opacity-80">{n}</span>
            </button>
          );
        })}
      </div>

      {error && <p role="alert" className="mt-4 text-seal">{error}</p>}
      {!data && !error && <p className="py-10 text-center text-[16px] text-ink-3">불러오는 중이에요…</p>}
      {data && (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[760px] border-collapse text-[15px]">
            <caption className="sr-only">사업기간 종료 예정 사업 목록</caption>
            <thead>
              <tr className="border-t-2 border-ink bg-paper text-left text-[15px] text-ink">
                {["종료월", "시도", "지구", "블록", "세대수", "최근 고시"].map((h) => (
                  <th key={h} scope="col" className={`border-b border-rule px-4 py-3 font-semibold ${h === "세대수" ? "text-right" : ""}`}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shown.length === 0 && <tr><td colSpan={6} className="border-b border-rule px-4 py-10 text-center text-ink-3">이 조건에 끝나는 사업이 없어요.</td></tr>}
              {shown.map((e) => (
                <tr key={e.district + e.label + e.end} className="border-b border-rule hover:bg-paper">
                  <td className="whitespace-nowrap px-4 py-3"><span className="num rounded bg-due px-2 py-0.5 font-semibold text-due-ink">{dot(e.end)}</span></td>
                  <td className="whitespace-nowrap px-4 py-3 text-ink-2">{e.sido}</td>
                  <td className="px-4 py-3">
                    <Link to={`/d/${encodeURIComponent(e.district)}`} className="font-semibold text-ink underline-offset-4 hover:text-gazette hover:underline">{e.district}</Link>
                    {NEW_TOWN.includes(e.district) && <span className="ml-2 rounded border border-gazette/40 px-1.5 text-[12px] font-semibold text-gazette">3기 신도시</span>}
                  </td>
                  <td className="px-4 py-3 text-ink-2">{e.block ?? <span className="text-[14px] text-ink-3" title={e.label}>블록 미기재</span>}</td>
                  <td className="num whitespace-nowrap px-4 py-3 text-right text-ink-2">{e.units != null ? fmt(e.units) : "–"}</td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <a href={e.last.url} target="_blank" rel="noreferrer" title={`최근 고시(${e.last.type}) 전자관보 원문 새 창 열기`}
                      className="num text-[14px] text-gazette underline underline-offset-4 hover:text-gazette-deep">{e.last.no}</a>
                    <span className="num ml-2 text-[13px] text-ink-3">{e.last.date}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {list.length > 15 && (
            <div className="mt-5 text-center">
              <button type="button" onClick={() => setMore(!more)}
                className="h-12 rounded-md border border-rule-strong bg-sheet px-6 text-[16px] font-medium text-ink-2 hover:border-ink-3 hover:text-ink focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-gazette/25">
                {more ? "접기" : <>나머지 <span className="num">{list.length - 15}</span>건 더 보기</>}
              </button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export default function Home() {
  const { data, error } = useIndex();
  const { data: ending } = useEnding();
  const from = thisMonth();
  const soon = ending ? ending.blocks.filter((e) => e.end >= from && e.end <= addMonths(from, 6)).length : null;
  const examples = data ? EXAMPLES.map((q) => ({ q, d: search(data, q, 1)[0]?.d.name })).filter((x) => x.d) : [];

  return (
    <PublicShell footer={
      <>
        <p className="mt-2">자료: 대한민국 전자관보 국토교통부 고시(공공주택 건설사업계획 승인·변경·취소). 2017년 이전 고시는 선행 승인을 잇는 데 필요한 것만 넣었어요.</p>
        {data && <p>사업기간 종료월은 각 사업의 최근 고시 원문에서 읽은 값이에요(유효 사업 {fmt(data.endCoverage.valid)}개 중 {fmt(data.endCoverage.have)}개 확인). 지도 경계: {map.source}.</p>}
        <p className="mt-2">이 사이트는 고시를 정리한 참고 자료예요. 공식 확인이 필요하면 표의 고시번호를 눌러 전자관보 원문을 확인해 주세요.</p>
      </>
    }>
      <section className="border-b border-rule bg-paper">
        <div className="mx-auto max-w-[1200px] px-5 pb-12 pt-12 md:pb-14 md:pt-16">
          <p className="text-[16px] font-semibold text-gazette">전자관보 고시 기준{data ? ` · 2017.01 – ${ym(data.asOf)}` : ""}</p>
          <h1 className="mt-3 text-[30px] font-bold leading-[1.25] tracking-[-0.03em] text-ink md:text-[40px] [text-wrap:balance]">공공주택 사업계획 승인 이력</h1>
          <p className="mt-3 max-w-[60ch] text-[17px] leading-[1.6] text-ink-2">국토교통부 공공주택 건설사업계획 승인·변경·취소 고시를 지구와 블록별로 이어서 보여 드려요.</p>
          <div className="mt-8 max-w-[760px]"><SearchBox big /></div>
          {examples.length > 0 && (
            <p className="mt-4 flex flex-wrap items-center gap-2 text-[15px] text-ink-3">
              <span>자주 찾는 검색어</span>
              {examples.map((x) => (
                <Link key={x.q} to={`/d/${encodeURIComponent(x.d!)}`} className="num rounded-full border border-rule bg-sheet px-3.5 py-1.5 text-[14px] text-ink-2 hover:border-gazette hover:text-gazette">{x.q}</Link>
              ))}
            </p>
          )}
        </div>
      </section>

      <div className="mx-auto max-w-[1200px] px-5">
        {error && <p role="alert" className="mt-8 rounded-md border border-seal/40 bg-sheet p-4 text-seal">{error}</p>}
        {data && (
          <>
            <section aria-label="한눈에 보기" className="mt-8 grid grid-cols-2 gap-3 sm:mt-10 sm:gap-4 lg:grid-cols-4">
              <Figure label="지구" value={fmt(data.totals.districts)} unit="곳" note="공공주택지구 등 사업 지구" />
              <Figure label="사업(블록)" value={fmt(data.totals.projects)} unit="개" note="블록 단위 사업계획" />
              <Figure label="고시" value={fmt(data.totals.notices)} unit="건" note="승인·변경·정정·취소 고시" />
              <Figure label="6개월 안 사업기간 종료" value={soon == null ? "–" : String(soon)} unit="건" note={`${dot(from)} – ${dot(addMonths(from, 6))}`} tone="due" />
            </section>
            <div className="mt-16"><EndingTable /></div>
            <div className="mt-16"><Regions data={data} /></div>
          </>
        )}
      </div>
    </PublicShell>
  );
}
