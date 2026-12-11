import { useState } from "react";
import { Link } from "react-router";
import PublicShell from "../components/PublicShell";
import KoreaMap, { MapLegend, NewTownInset, type MapScale } from "../components/KoreaMap";
import { NEW_TOWN, NEW_TOWN_KEY, SIDO_NAME, regionKey, regionLabel, SIDO_ORDER, addMonths, fmt, thisMonth, useEnding, useIndex, ym, type Ending, type Index } from "../lib/history";
import map from "../data/sido-paths.json";

const dot = (s: string) => s.replace("-", ".");
const monthsLeft = (end: string, now: string) => (Number(end.slice(0, 4)) - Number(now.slice(0, 4))) * 12 + Number(end.slice(5, 7)) - Number(now.slice(5, 7));

const SCALE: MapScale = { cuts: [15, 25, 35, 50], labels: ["14 이하", "15~24", "25~34", "35~49", "50개 이상"] };
const label = (k: string) => (k === NEW_TOWN_KEY ? "3기 신도시" : SIDO_NAME[k]);

const card = "rounded-3xl bg-sheet";

/** 둥근 알약 버튼(토스형 거르기). */
function Pill({ on, onClick, children, disabled }: { on: boolean; onClick: () => void; children: React.ReactNode; disabled?: boolean }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={on} disabled={disabled}
      className={`h-7 shrink-0 rounded-full px-2.5 text-[12.5px] font-semibold transition-colors duration-150 active:scale-[0.97] disabled:opacity-35 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gazette/50 ${on ? "bg-ink text-sheet" : "bg-wash text-ink-2 hover:bg-rule"}`}>
      {children}
    </button>
  );
}

/** 왼쪽: 지도 카드. 시도를 누르면 오른쪽 목록이 그 시도로 바뀐다. */
function MapCard({ data, selected, onSelect }: { data: Index; selected: string | null; onSelect: (s: string | null) => void }) {
  const [hover, setHover] = useState<string | null>(null);
  const values = Object.fromEntries(data.sido.map((s) => [s.sido, s.districts]));
  const focus = hover ?? selected;
  const nt = data.districts.filter((d) => NEW_TOWN.includes(d.name));
  const fs = focus === NEW_TOWN_KEY
    ? { key: focus, districts: nt.length, projects: nt.reduce((n, d) => n + d.projects, 0), units: nt.reduce((n, d) => n + d.units, 0), to: "/g/3기신도시", go: "3기 신도시 블록별 승인 흐름 표 보기" }
    : focus ? (() => { const s = data.sido.find((x) => x.sido === focus)!; return { key: focus, districts: s.districts, projects: s.projects, units: null as number | null, to: `/r/${regionKey(focus)}`, go: `${regionLabel(regionKey(focus))} 블록별 승인 흐름 표 보기` }; })() : null;
  return (
    <section aria-labelledby="map-h" className={`${card} flex flex-col p-5 md:p-7`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="map-h" className="text-[20px] font-bold tracking-[-0.02em]">지도로 보기</h2>
        <MapLegend scale={SCALE} />
      </div>
      <div className="mx-auto mt-2 w-full max-w-[720px]">
        <KoreaMap values={values} scale={SCALE} unit="지구" hover={hover} selected={selected} onHover={setHover} onSelect={(s) => onSelect(selected === s ? null : s)} />
      </div>
      <p className="text-center text-[13px] text-ink-3">색과 숫자는 시도별 지구 수예요</p>
      <div className="mt-4"><NewTownInset selected={selected === NEW_TOWN_KEY} onSelect={() => onSelect(selected === NEW_TOWN_KEY ? null : NEW_TOWN_KEY)} /></div>

      <div className="mt-4 rounded-2xl bg-sheet-2 p-4" aria-live="polite">
        {fs ? (
          <>
            <div className="flex items-baseline justify-between gap-3">
              <p className="text-[17px] font-bold">{label(fs.key)}</p>
              {selected === fs.key && <button type="button" onClick={() => onSelect(null)} className="text-[13px] font-medium text-ink-3 hover:text-ink">선택 해제</button>}
            </div>
            <dl className="mt-2 grid grid-cols-3 gap-2 text-[13px] text-ink-3">
              <div><dt>지구</dt><dd className="num text-[18px] font-bold text-ink">{fmt(fs.districts)}</dd></div>
              <div><dt>사업</dt><dd className="num text-[18px] font-bold text-ink">{fmt(fs.projects)}</dd></div>
              {fs.units != null && <div><dt>유효 세대수</dt><dd className="num text-[18px] font-bold text-ink">{fmt(fs.units)}</dd></div>}
            </dl>
            <Link to={fs.to} className="mt-3 flex h-12 items-center justify-center rounded-xl bg-gazette text-[15px] font-semibold text-sheet transition-colors hover:bg-gazette-deep active:scale-[0.99]">
              {fs.go}
            </Link>
          </>
        ) : (
          <p className="py-2 text-center text-[14px] text-ink-3">시도나 3기 신도시 구획을 누르면 오른쪽 목록이 그 지역으로 바뀌어요.</p>
        )}
      </div>
    </section>
  );
}

/** 목록 한 줄(촘촘한 리스트): 종료 달 · 지구와 블록 · 남은 기간 · 최근 고시. */
function Row({ e, now }: { e: Ending; now: string }) {
  const m = monthsLeft(e.end, now);
  const hot = m <= 1;
  return (
    <li className="group relative grid grid-cols-[3.25rem_minmax(0,1fr)_auto] items-center gap-x-3 border-b border-rule-soft px-2 py-2 last:border-b-0 hover:bg-sheet-2">
      <span className={`num rounded-md py-0.5 text-center text-[12px] font-bold ${hot ? "bg-due text-due-ink" : "bg-gazette-wash text-gazette"}`}>{e.end.slice(2).replace("-", ".")}</span>
      <span className="min-w-0 truncate text-[13.5px] leading-5">
        <Link to={`/d/${encodeURIComponent(e.district)}`} className="font-semibold text-ink after:absolute after:inset-0">{e.district}</Link>
        {NEW_TOWN.includes(e.district) && <span className="ml-1 rounded bg-gazette-wash px-1 py-px align-[1px] text-[10.5px] font-semibold text-gazette">3기</span>}
        <span className="ml-1.5 text-ink-2">{e.block ?? <span className="text-ink-3">블록 미기재</span>}</span>
        <span className="ml-1.5 text-[12px] text-ink-3">{e.sido}{e.units != null && <> · <span className="num">{fmt(e.units)}</span>세대</>}</span>
      </span>
      <span className="flex items-center gap-2 whitespace-nowrap text-[12px]">
        <span className={`font-semibold ${hot ? "text-due-ink" : "text-ink-2"}`}>{m <= 0 ? "이번 달" : `${m}개월 후`}</span>
        <a href={e.last.url} target="_blank" rel="noreferrer" title={`최근 고시(${e.last.type}) ${e.last.date} 전자관보 원문 열기`}
          className="num relative z-10 hidden w-[6.6rem] text-right text-ink-3 hover:text-gazette hover:underline sm:inline">{e.last.no}</a>
      </span>
    </li>
  );
}

/** 오른쪽: 6개월 안에 사업기간이 끝나는 사업 목록. */
function EndingCard({ blocks, sido, onClearSido }: { blocks: Ending[] | null; sido: string | null; onClearSido: () => void }) {
  const [month, setMonth] = useState<string | null>(null);
  const now = thisMonth();
  const months = Array.from({ length: 7 }, (_, i) => addMonths(now, i));
  const bySido = (blocks ?? []).filter((e) => !sido || (sido === NEW_TOWN_KEY ? NEW_TOWN.includes(e.district) : e.sido === sido));
  const list = month ? bySido.filter((e) => e.end === month) : bySido;
  const order = (e: Ending) => SIDO_ORDER.indexOf(e.sido);
  const sorted = [...list].sort((a, b) => a.end.localeCompare(b.end) || order(a) - order(b) || a.district.localeCompare(b.district, "ko"));
  return (
    <section aria-labelledby="end-h" className={`${card} flex min-h-0 flex-col p-4 md:p-5`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="end-h" className="text-[17px] font-bold tracking-[-0.02em]">6개월 안에 끝나는 사업</h2>
          <p className="mt-0.5 text-[12.5px] text-ink-3">{dot(now)} – {dot(months[6])} · 사업기간 종료가 빠른 순</p>
        </div>
        <p className="text-right">
          <span className="num text-[24px] font-bold leading-none tracking-[-0.02em] text-due-ink">{blocks ? list.length : "–"}</span>
          <span className="ml-0.5 text-[13px] font-semibold text-ink-2">건</span>
        </p>
      </div>

      {sido && (
        <div className="mt-3 flex items-center gap-2 rounded-xl bg-gazette-wash px-3 py-2 text-[13px]">
          <span className="font-semibold text-gazette">{label(sido)}</span>
          <span className="text-ink-2">만 보는 중</span>
          <button type="button" onClick={onClearSido} className="ml-auto rounded-lg px-2 py-1 text-[13px] font-semibold text-gazette hover:bg-sheet">전국 보기</button>
        </div>
      )}

      <div role="group" aria-label="종료 달로 거르기" className="-mx-1 mt-3 flex gap-1 overflow-x-auto px-1 pb-1 [scrollbar-width:none]">
        <Pill on={month === null} onClick={() => setMonth(null)}>전체 <span className="num ml-0.5 opacity-70">{bySido.length}</span></Pill>
        {months.map((m) => {
          const n = bySido.filter((e) => e.end === m).length;
          return <Pill key={m} on={month === m} disabled={!n} onClick={() => setMonth(month === m ? null : m)}>{Number(m.slice(5))}월 <span className="num ml-0.5 opacity-70">{n}</span></Pill>;
        })}
      </div>

      <div className="-mx-2 mt-2 min-h-0 flex-1 overflow-y-auto lg:max-h-[1000px]">
        {!blocks && <p className="py-16 text-center text-[15px] text-ink-3">불러오는 중이에요…</p>}
        {blocks && sorted.length === 0 && <p className="py-16 text-center text-[15px] text-ink-3">이 조건에 끝나는 사업이 없어요.</p>}
        <ul>{sorted.map((e) => <Row key={e.district + e.label + e.end} e={e} now={now} />)}</ul>
      </div>
    </section>
  );
}

export default function Home() {
  const { data, error } = useIndex();
  const { data: ending } = useEnding();
  const [sido, setSido] = useState<string | null>(null);
  const now = thisMonth();
  const blocks = ending ? ending.blocks.filter((e) => e.end >= now && e.end <= addMonths(now, 6)) : null;

  return (
    <PublicShell footer={
      <>
        <p>자료: 대한민국 전자관보 국토교통부 고시(공공주택 건설사업계획 승인·변경·취소). 2017년 이전 고시는 선행 승인을 잇는 데 필요한 것만 넣었어요.</p>
        {data && <p>사업기간 종료월은 각 사업의 최근 고시 원문에서 읽은 값이에요(유효 사업 {fmt(data.endCoverage.valid)}개 중 {fmt(data.endCoverage.have)}개 확인). 지도 경계: {map.source}.</p>}
      </>
    }>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-x-6 gap-y-3 px-1">
        <div>
          <h1 className="text-[24px] font-bold tracking-[-0.03em] md:text-[28px]">공공주택 사업계획 승인 이력</h1>
          <p className="mt-1 text-[15px] text-ink-3">전자관보 고시를 지구·블록별로 이었어요{data ? ` · ${ym(data.asOf)} 기준` : ""}</p>
        </div>
        {data && (
          <dl className="flex gap-2">
            {[["지구", data.totals.districts], ["사업", data.totals.projects], ["고시", data.totals.notices]].map(([k, v]) => (
              <div key={k} className="rounded-2xl bg-sheet px-4 py-2.5">
                <dt className="text-[12px] font-medium text-ink-3">{k}</dt>
                <dd className="num text-[18px] font-bold leading-tight">{fmt(v as number)}</dd>
              </div>
            ))}
          </dl>
        )}
      </div>

      {error && <p role="alert" className="mb-4 rounded-2xl bg-sheet p-4 text-seal">{error}</p>}
      {data && (
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
          <MapCard data={data} selected={sido} onSelect={setSido} />
          <EndingCard blocks={blocks} sido={sido} onClearSido={() => setSido(null)} />
        </div>
      )}
    </PublicShell>
  );
}
