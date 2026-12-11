import { useState } from "react";
import { Link } from "react-router";
import Shell from "../components/Shell";
import HistoryTable, { TableNotes } from "../components/HistoryTable";
import { NEW_TOWN, NEW_TOWN_KEY, SIDO_NAME, endsSoon, fmt, useIndex, useSido, type Project } from "../lib/history";

const toggle = (on: boolean) => `rounded-md border px-3 py-1.5 text-sm ${on ? "border-[#18222f] bg-[#18222f] text-white" : "border-[#c9d1db] bg-white hover:bg-[#eef1f5]"}`;

/** 3기 신도시 지구만 모아 요약 카드와 블록 흐름 표로 보여 준다. */
export default function NewTown() {
  const { data } = useIndex();
  const gg = useSido("경기");
  const ic = useSido("인천");
  const [pick, setPick] = useState<string | null>(null);
  const [hideCancel, setHideCancel] = useState(false);
  const [finalOnly, setFinalOnly] = useState(false);
  const [soonOnly, setSoonOnly] = useState(false);

  const ds = NEW_TOWN.map((n) => data?.districts.find((d) => d.name === n)).filter((d) => !!d);
  const projectsOf = (name: string): Project[] => gg.data?.districts[name] ?? ic.data?.districts[name] ?? [];
  const ready = !!gg.data && !!ic.data;
  const valid = (name: string) => projectsOf(name).filter((p) => p.state === "유효");
  const soon = (name: string) => valid(name).filter((p) => endsSoon(p.end)).length;
  const groups = ds
    .filter((d) => !pick || d.name === pick)
    .map((d) => ({ district: d.name, sub: `${d.sido} ${d.sigungu ?? ""}`.trim(), projects: projectsOf(d.name).filter((p) => !soonOnly || (p.state === "유효" && endsSoon(p.end))) }))
    .filter((g) => g.projects.length);
  const totalUnits = ds.reduce((n, d) => n + d.units, 0);

  return (
    <Shell active={NEW_TOWN_KEY} trail={[{ label: "3기 신도시" }]}>
      <h1 className="text-[26px] font-bold tracking-[-0.025em] md:text-[30px]">3기 신도시</h1>
      <p className="mt-1 max-w-[72ch] text-[15px] leading-relaxed text-[#4a5563]">
        남양주왕숙(왕숙2 포함), 하남교산, 인천계양, 고양창릉, 부천대장과 2021년에 추가 지정된 광명시흥의 블록별 승인 이력이에요.
        {data && <> 지구 {ds.length}개, 사업 {fmt(ds.reduce((n, d) => n + d.projects, 0))}개, 유효 사업 세대수 합계 {fmt(totalUnits)}세대예요.</>}
      </p>

      <ul className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {ds.map((d) => {
          const on = pick === d.name;
          return (
            <li key={d.name}>
              <button onClick={() => setPick(on ? null : d.name)} aria-pressed={on}
                className={`w-full rounded-lg border p-3 text-left transition-colors ${on ? "border-[#1f5fa8] bg-[#eaf1f9]" : "border-[#d7dde5] bg-white hover:border-[#1f5fa8]/50"}`}>
                <span className="flex items-baseline justify-between gap-2">
                  <span className="text-[15px] font-bold">{d.name}</span>
                  <span className="text-xs text-[#5b6675]">{SIDO_NAME[d.sido].replace(/특별시|광역시|도$/, "")} {d.sigungu}</span>
                </span>
                <span className="mt-2 grid grid-cols-3 gap-2 text-xs text-[#5b6675]">
                  <span>사업<b className="block text-[15px] tabular-nums text-[#18222f]">{d.projects}</b></span>
                  <span>세대수<b className="block text-[15px] tabular-nums text-[#18222f]">{fmt(d.units)}</b></span>
                  <span>6개월 안 종료<b className={`block text-[15px] tabular-nums ${ready && soon(d.name) ? "text-[#8a4b00]" : "text-[#18222f]"}`}>{ready ? soon(d.name) : "…"}</b></span>
                </span>
                <span className="mt-2 block text-xs text-[#5b6675]">최근 고시 {d.last}</span>
              </button>
            </li>
          );
        })}
      </ul>

      <div className="mt-5 flex flex-wrap items-center gap-2">
        {pick && <button onClick={() => setPick(null)} className={toggle(false)}>전체 지구 보기</button>}
        <button onClick={() => setSoonOnly(!soonOnly)} aria-pressed={soonOnly} className={toggle(soonOnly)}>6개월 안 종료만</button>
        <button onClick={() => setHideCancel(!hideCancel)} aria-pressed={hideCancel} className={toggle(hideCancel)}>{hideCancel ? "취소된 사업 숨기는 중" : "취소된 사업 숨기기"}</button>
        <div role="group" aria-label="변경승인 보기" className="flex overflow-hidden rounded-md border border-[#c9d1db] bg-white text-sm">
          {([[false, "변경 전체"], [true, "최종 변경만"]] as const).map(([v, t]) => (
            <button key={t} onClick={() => setFinalOnly(v)} aria-pressed={finalOnly === v} className={`px-3 py-1.5 ${finalOnly === v ? "bg-[#18222f] text-white" : "hover:bg-[#eef1f5]"}`}>{t}</button>
          ))}
        </div>
        <span className="text-sm text-[#5b6675]">카드를 누르면 그 지구만 보여요.</span>
      </div>

      <div className="mt-4">
        {(gg.error || ic.error) && <p role="alert" className="text-[#b42318]">{gg.error || ic.error}</p>}
        {!ready ? <p className="text-sm text-[#5b6675]">불러오는 중이에요…</p> : (
          <HistoryTable groups={groups} showDistrict hideCancel={hideCancel} finalOnly={finalOnly} maxHeight="calc(100vh - 150px)" />
        )}
      </div>
      <TableNotes />
      <p className="mt-6 text-sm text-[#5b6675]">각 지구는 <Link to="/r/경기" className="text-[#1f5fa8] hover:underline">경기</Link>·<Link to="/r/인천" className="text-[#1f5fa8] hover:underline">인천</Link> 탭에도 ‘3기 신도시’ 표시와 함께 나와요.</p>
    </Shell>
  );
}
