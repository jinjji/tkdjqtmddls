import { useState } from "react";
import { Link } from "react-router";
import Shell from "../components/Shell";
import HistoryTable, { TableNotes } from "../components/HistoryTable";
import { PageHead, Segmented, Toggle, Toolbar } from "../components/ui";
import { NEW_TOWN, NEW_TOWN_KEY, endsSoon, fmt, useIndex, useSido, type Project } from "../lib/history";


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
      <PageHead title="3기 신도시"
        meta={data && <>지구 <span className="num">{ds.length}</span> · 사업 <span className="num">{fmt(ds.reduce((n, d) => n + d.projects, 0))}</span> · 유효 세대수 <span className="num">{fmt(totalUnits)}</span></>}>
        <p className="mt-1.5 max-w-[72ch] text-[13px] leading-relaxed text-ink-3">남양주왕숙(왕숙2 포함), 하남교산, 인천계양, 고양창릉, 부천대장의 블록별 승인 흐름이에요. 아래에서 지구를 고르면 그 지구만 보여요.</p>
      </PageHead>

      <div role="tablist" aria-label="지구 고르기" className="mb-5 flex overflow-x-auto overflow-y-hidden border-b border-rule">
        {[null, ...ds.map((d) => d.name)].map((name) => {
          const on = pick === name;
          const d = name ? ds.find((x) => x.name === name) : null;
          const n = ready ? (name ? soon(name) : ds.reduce((k, x) => k + soon(x.name), 0)) : null;
          const units = d ? d.units : totalUnits;
          return (
            <button key={name ?? "all"} type="button" role="tab" aria-selected={on} onClick={() => setPick(name)}
              className={`-mb-px shrink-0 border-b-2 px-3.5 pb-2.5 pt-1 text-left transition-colors duration-100 ${on ? "border-ink" : "border-transparent hover:border-rule-strong"}`}>
              <span className={`block text-[13px] ${on ? "font-semibold text-ink" : "font-medium text-ink-2"}`}>{name ?? "전체"}</span>
              <span className="mt-0.5 flex items-center gap-1.5 text-[11.5px] text-ink-3">
                <span className="num">{fmt(units)}</span>세대
                {n ? <span className="flex items-center gap-1 text-due-ink"><span aria-hidden className="size-1.5 rounded-full bg-due-dot" />{n}</span> : null}
              </span>
            </button>
          );
        })}
      </div>

      <Toolbar>
        <Toggle on={soonOnly} onClick={() => setSoonOnly(!soonOnly)}>6개월 안 종료만</Toggle>
        <Toggle on={hideCancel} onClick={() => setHideCancel(!hideCancel)}>취소 숨기기</Toggle>
        <Segmented label="변경승인 보기" value={finalOnly} onChange={setFinalOnly} options={[[false, "변경 전체"], [true, "최종 변경만"]] as const} />
      </Toolbar>

      <div className="mt-4">
        {(gg.error || ic.error) && <p role="alert" className="text-seal">{gg.error || ic.error}</p>}
        {!ready ? <p className="text-[13px] text-ink-3">불러오는 중이에요…</p> : (
          <HistoryTable groups={groups} showDistrict hideCancel={hideCancel} finalOnly={finalOnly} maxHeight="calc(100vh - 150px)" />
        )}
      </div>
      <TableNotes />
      <p className="mt-4 text-[12px] text-ink-3">각 지구는 <Link to="/r/경기" className="text-ink-2 underline decoration-ink-4 underline-offset-2 hover:text-ink">경기</Link>·<Link to="/r/인천" className="text-ink-2 underline decoration-ink-4 underline-offset-2 hover:text-ink">인천</Link> 탭에도 ‘3기’ 표시와 함께 나와요.</p>
    </Shell>
  );
}
