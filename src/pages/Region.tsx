import { useMemo, useState } from "react";
import { Link, useParams } from "react-router";
import Shell from "../components/Shell";
import HistoryTable, { TableNotes } from "../components/HistoryTable";
import { SIDO_NAME, endsSoon, fmt, useIndex, useSido, type DistrictSummary } from "../lib/history";

export function Badges({ d }: { d: DistrictSummary }) {
  return (
    <span className="flex flex-wrap gap-1.5">
      {d.cancel > 0 && <span className="rounded border border-[#b42318]/30 px-1.5 py-px text-xs text-[#b42318]">취소 {d.cancel}</span>}
      {d.pre2017 && <span className="rounded border border-[#8a94a3]/50 px-1.5 py-px text-xs text-[#4a5563]">2017년 이전 이력</span>}
      {d.outside > 0 && <span className="rounded border border-[#8a94a3]/50 px-1.5 py-px text-xs text-[#4a5563]" title="선행 승인이 있으나 그 고시를 목록에서 찾지 못한 행">선행 미수록 {d.outside}</span>}
      {d.flags > 0 && <span className="rounded border border-[#a86b12]/40 px-1.5 py-px text-xs text-[#8a560c]" title="값 비교에서 차이가 있었거나 확인 메모가 있는 행">확인 메모 {d.flags}</span>}
    </span>
  );
}

const chip = (on: boolean) => `rounded-full border px-3 py-1 text-sm ${on ? "border-[#18222f] bg-[#18222f] text-white" : "border-[#c9d1db] bg-white hover:bg-[#eef1f5]"}`;
const toggle = (on: boolean) => `rounded-md border px-3 py-1.5 text-sm ${on ? "border-[#18222f] bg-[#18222f] text-white" : "border-[#c9d1db] bg-white hover:bg-[#eef1f5]"}`;
const squash = (s: string) => s.toUpperCase().replace(/\s|-/g, "");

export default function Region() {
  const { sido = "" } = useParams();
  const { data, error } = useIndex();
  const { data: detail, error: e2 } = useSido(SIDO_NAME[sido] ? sido : undefined);
  const [sg, setSg] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [hideCancel, setHideCancel] = useState(false);
  const [finalOnly, setFinalOnly] = useState(false);
  const [soonOnly, setSoonOnly] = useState(false);

  const all = useMemo(() => (data ? data.districts.filter((d) => d.sido === sido) : []), [data, sido]);
  const sigungu = useMemo(() => {
    const m = new Map<string, number>();
    all.forEach((d) => m.set(d.sigungu ?? "기타", (m.get(d.sigungu ?? "기타") ?? 0) + 1));
    return [...m].sort((a, b) => a[0].localeCompare(b[0], "ko"));
  }, [all]);

  if (data && !SIDO_NAME[sido]) {
    return (
      <Shell active={null}>
        <p>‘{sido}’ 시도를 찾지 못했어요. 왼쪽 탭이나 <Link to="/" className="text-[#1f5fa8] underline">전국 지도</Link>에서 골라 주세요.</p>
      </Shell>
    );
  }

  const term = squash(q.trim());
  const digits = q.replace(/\D/g, "");
  const groups = all
    .filter((d) => !sg || (d.sigungu ?? "기타") === sg)
    .sort((a, b) => a.name.localeCompare(b.name, "ko"))
    .map((d) => {
      let projects = detail?.districts[d.name] ?? [];
      const nameHit = !term || squash(d.name).includes(term) || d.aliases.some((a) => squash(a).includes(term));
      if (!nameHit) {
        projects = projects.filter((p) => squash(p.block ?? p.label).includes(term) || (digits.length >= 4 && p.rows.some((r) => r.no.replace(/\D/g, "").includes(digits))));
      }
      if (soonOnly) projects = projects.filter((p) => p.state === "유효" && endsSoon(p.end));
      return { district: d.name, sub: sido === "세종" ? null : d.sigungu, projects };
    })
    .filter((g) => g.projects.length);
  const total = data?.sido.find((s) => s.sido === sido);
  const soonCount = all.reduce((n, d) => n + (detail?.districts[d.name] ?? []).filter((p) => p.state === "유효" && endsSoon(p.end)).length, 0);

  return (
    <Shell active={sido} trail={[{ label: SIDO_NAME[sido] ?? sido }]}>
      <div className="flex flex-wrap items-end gap-x-4 gap-y-1">
        <h1 className="text-[26px] font-bold tracking-[-0.025em] md:text-[30px]">{SIDO_NAME[sido]}</h1>
        {total && <p className="pb-1 text-[15px] text-[#4a5563]">지구 {fmt(total.districts)}개, 사업 {fmt(total.projects)}개, 고시 {fmt(total.notices)}건</p>}
      </div>
      {(error || e2) && <p role="alert" className="mt-4 text-[#b42318]">{error || e2}</p>}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <label className="sr-only" htmlFor="rq">지구·블록·고시번호로 거르기</label>
        <input id="rq" value={q} onChange={(e) => setQ(e.target.value)} placeholder="지구·블록·고시번호로 거르기" className="h-9 w-60 rounded-md border border-[#c9d1db] bg-white px-3 text-sm focus:border-[#1f5fa8] focus:outline-none focus:ring-2 focus:ring-[#1f5fa8]/25" />
        <button onClick={() => setSoonOnly(!soonOnly)} aria-pressed={soonOnly} className={toggle(soonOnly)}>6개월 안 종료만{detail ? ` ${soonCount}` : ""}</button>
        <button onClick={() => setHideCancel(!hideCancel)} aria-pressed={hideCancel} className={toggle(hideCancel)}>{hideCancel ? "취소된 사업 숨기는 중" : "취소된 사업 숨기기"}</button>
        <div role="group" aria-label="변경승인 보기" className="flex overflow-hidden rounded-md border border-[#c9d1db] bg-white text-sm">
          {([[false, "변경 전체"], [true, "최종 변경만"]] as const).map(([v, t]) => (
            <button key={t} onClick={() => setFinalOnly(v)} aria-pressed={finalOnly === v} className={`px-3 py-1.5 ${finalOnly === v ? "bg-[#18222f] text-white" : "hover:bg-[#eef1f5]"}`}>{t}</button>
          ))}
        </div>
      </div>
      {sigungu.length > 1 && (
        <div role="group" aria-label="시군구로 거르기" className="mt-3 flex flex-wrap gap-1.5">
          <button onClick={() => setSg(null)} aria-pressed={sg === null} className={chip(sg === null)}>전체 {all.length}</button>
          {sigungu.map(([g, n]) => <button key={g} onClick={() => setSg(sg === g ? null : g)} aria-pressed={sg === g} className={chip(sg === g)}>{g} {n}</button>)}
        </div>
      )}

      <div className="mt-4">
        {!detail && !e2 ? <p className="text-sm text-[#5b6675]">불러오는 중이에요…</p> : (
          <HistoryTable groups={groups} showDistrict hideCancel={hideCancel} finalOnly={finalOnly} maxHeight="calc(100vh - 150px)" />
        )}
      </div>
      <TableNotes />
    </Shell>
  );
}
