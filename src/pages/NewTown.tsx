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
      <PageHead eyebrow="모아 보기" title="3기 신도시"
        meta={data && <>지구 <span className="num">{ds.length}</span> · 사업 <span className="num">{fmt(ds.reduce((n, d) => n + d.projects, 0))}</span> · 유효 세대수 <span className="num">{fmt(totalUnits)}</span></>}>
        <p className="mt-2 max-w-[72ch] text-[14px] leading-relaxed text-ink-2">남양주왕숙(왕숙2 포함), 하남교산, 인천계양, 고양창릉, 부천대장과 2021년에 추가 지정된 광명시흥의 블록별 승인 흐름이에요. 지구를 누르면 그 지구만 보여요.</p>
      </PageHead>

      <ul className="mb-4 grid grid-cols-2 gap-2 md:grid-cols-4 xl:grid-cols-7">
        {ds.map((d) => {
          const on = pick === d.name;
          const n = ready ? soon(d.name) : null;
          return (
            <li key={d.name}>
              <button type="button" onClick={() => setPick(on ? null : d.name)} aria-pressed={on}
                className={`h-full w-full rounded-lg border px-3 py-2.5 text-left active:scale-[0.98] ${on ? "border-gazette bg-gazette-wash shadow-[inset_3px_0_0_var(--color-gazette)]" : "border-rule bg-sheet hover:border-rule-strong"}`}>
                <span className="block text-[14px] font-semibold text-ink">{d.name}</span>
                <span className="block text-[11px] text-ink-3">{d.sido} {d.sigungu}</span>
                <span className="mt-2 flex items-baseline gap-1">
                  <span className="num text-[20px] font-semibold leading-none text-ink">{fmt(d.units)}</span>
                  <span className="text-[11px] text-ink-3">세대 · 사업 <span className="num">{d.projects}</span></span>
                </span>
                <span className={`mt-1.5 block text-[11px] ${n ? "font-medium text-due-ink" : "text-ink-4"}`}>{n == null ? "…" : n ? `6개월 안 종료 ${n}건` : "6개월 안 종료 없음"}</span>
              </button>
            </li>
          );
        })}
      </ul>

      <Toolbar>
        {pick ? <Toggle on onClick={() => setPick(null)}>{pick} · 전체 보기</Toggle> : <span className="mr-1 text-[13px] font-semibold text-ink">7개 지구 전체</span>}
        <Toggle on={soonOnly} onClick={() => setSoonOnly(!soonOnly)}>6개월 안 종료만</Toggle>
        <Toggle on={hideCancel} onClick={() => setHideCancel(!hideCancel)}>취소 숨기기</Toggle>
        <Segmented label="변경승인 보기" value={finalOnly} onChange={setFinalOnly} options={[[false, "변경 전체"], [true, "최종 변경만"]] as const} />
      </Toolbar>

      <div className="mt-3">
        {(gg.error || ic.error) && <p role="alert" className="text-seal">{gg.error || ic.error}</p>}
        {!ready ? <p className="text-sm text-ink-3">불러오는 중이에요…</p> : (
          <HistoryTable groups={groups} showDistrict hideCancel={hideCancel} finalOnly={finalOnly} maxHeight="calc(100vh - 150px)" />
        )}
      </div>
      <TableNotes />
      <p className="mt-6 text-sm text-ink-3">각 지구는 <Link to="/r/경기" className="text-gazette hover:underline">경기</Link>·<Link to="/r/인천" className="text-gazette hover:underline">인천</Link> 탭에도 ‘3기 신도시’ 표시와 함께 나와요.</p>
    </Shell>
  );
}
